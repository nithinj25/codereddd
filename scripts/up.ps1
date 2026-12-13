$ErrorActionPreference = 'Stop'

$rootDir = Split-Path -Parent $PSScriptRoot
$kindName = 'code-redd'
$chartVersion = '0.42.6'
$chartRepo = 'https://open-telemetry.github.io/opentelemetry-helm-charts'
$chaosChartVersion = '2.8.9'

function Get-ToolPath([string]$name, [string]$fallbackPath) {
    $tool = Get-Command $name -ErrorAction SilentlyContinue
    if ($tool) {
        return $tool.Source
    }
    if (Test-Path -LiteralPath $fallbackPath) {
        return $fallbackPath
    }
    throw "Required command not found: $name"
}

$wingetLinks = Join-Path $env:LOCALAPPDATA 'Microsoft\WinGet\Links'
$kindExe = Get-ToolPath 'kind' (Join-Path $wingetLinks 'kind.exe')
$helmExe = Get-ToolPath 'helm' (Join-Path $wingetLinks 'helm.exe')
$kubectlExe = Get-ToolPath 'kubectl' (Join-Path $env:ProgramFiles 'Docker\Docker\resources\bin\kubectl.exe')
$dockerExe = Get-ToolPath 'docker' (Join-Path $env:ProgramFiles 'Docker\Docker\resources\bin\docker.exe')

& $dockerExe info --format '{{.ServerVersion}}' | Out-Null
if ($LASTEXITCODE -ne 0) {
    throw 'Docker Desktop is not ready. Start Docker Desktop and retry.'
}
$dockerServerVersion = (& $dockerExe info --format '{{.ServerVersion}}').Trim()
$investigatorImage = 'code-redd/investigator:demo'
$investigatorContainer = 'code-redd-investigator'

$receiverScript = Join-Path $PSScriptRoot 'alert_receiver.py'
if (Get-Command python -ErrorAction SilentlyContinue) {
    $oldReceivers = Get-CimInstance Win32_Process | Where-Object {
        $_.Name -match '^python(w)?\.exe$' -and $_.CommandLine -like "*$receiverScript*"
    }
    foreach ($oldReceiver in $oldReceivers) {
        Stop-Process -Id $oldReceiver.ProcessId -Force -ErrorAction SilentlyContinue
    }
}
& $dockerExe rm --force $investigatorContainer 2>$null | Out-Null
& $dockerExe build --tag $investigatorImage --file (Join-Path $rootDir 'investigator\Dockerfile') $rootDir
if ($LASTEXITCODE -ne 0) { throw 'Could not build the Docker investigator image' }
& $dockerExe run --detach --name $investigatorContainer --restart unless-stopped `
    --label 'app.kubernetes.io/name=code-redd-investigator' `
    --publish '9000:9000' `
    --env 'CODE_REDD_RUNTIME=docker' `
    --env "CODE_REDD_CONTAINER_NAME=$investigatorContainer" `
    --env "CODE_REDD_IMAGE=$investigatorImage" `
    --env "CODE_REDD_DOCKER_ENGINE=Docker Desktop $dockerServerVersion" `
    --env 'CODE_REDD_CLUSTER=code-redd' `
    --env 'CODE_REDD_RESOURCE_CAP=10 GB RAM / 6 CPU' `
    --env 'CODE_REDD_OTEL_CHART_VERSION=0.42.6' `
    $investigatorImage | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'Could not start the Docker investigator container on port 9000' }
$receiverReady = $false
for ($attempt = 0; $attempt -lt 20; $attempt++) {
    Start-Sleep -Seconds 1
    try {
        $health = Invoke-RestMethod -Uri 'http://127.0.0.1:9000/healthz' -TimeoutSec 2
        $receiverReady = $health.service -eq 'code-redd-demo-investigator'
        if ($receiverReady) { break }
    } catch {
        $receiverReady = $false
    }
}
if (-not $receiverReady) { throw 'Docker investigator did not become healthy on port 9000' }
$clusters = @()
try {
    $clusterOutput = @(& $kindExe get clusters 2>&1)
    if ($LASTEXITCODE -eq 0) { $clusters = $clusterOutput }
} catch {
    $clusters = @()
}
if ($clusters -notcontains $kindName) {
    & $kindExe create cluster --name $kindName --config (Join-Path $rootDir 'deploy\kind.yaml') --wait 5m
    if ($LASTEXITCODE -ne 0) { throw 'kind cluster creation failed' }
}

& $kindExe export kubeconfig --name $kindName
if ($LASTEXITCODE -ne 0) { throw 'kind kubeconfig export failed' }
& $kubectlExe config use-context "kind-$kindName" | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'kubectl context selection failed' }
& $kubectlExe wait --for=condition=Ready nodes --all --timeout=5m
if ($LASTEXITCODE -ne 0) { throw 'Kubernetes nodes did not become ready' }

& $helmExe repo add open-telemetry $chartRepo --force-update
if ($LASTEXITCODE -ne 0) { throw 'Helm repository setup failed' }
& $helmExe repo update open-telemetry
if ($LASTEXITCODE -ne 0) { throw 'Helm repository update failed' }

$valuesPath = Join-Path $rootDir 'deploy\otel-demo-values.yaml'
$alertsPath = Join-Path $rootDir 'deploy\alerts.yaml'
$prometheusConfigFingerprint = '{0}:{1}' -f `
    (Get-FileHash -LiteralPath $valuesPath -Algorithm SHA256).Hash, `
    (Get-FileHash -LiteralPath $alertsPath -Algorithm SHA256).Hash
$prometheusMarkerDir = Join-Path $env:TEMP 'code-redd'
$prometheusMarker = Join-Path $prometheusMarkerDir 'prometheus-config.sha256'
$previousFingerprint = ''
if (Test-Path -LiteralPath $prometheusMarker) {
    $previousFingerprint = (Get-Content -LiteralPath $prometheusMarker -Raw).Trim()
}
$existingPrometheus = @(& $kubectlExe get deployment/prometheus --namespace default -o name 2>$null)
$prometheusWasPresent = $LASTEXITCODE -eq 0 -and $existingPrometheus.Count -gt 0
$reloadPrometheus = $prometheusWasPresent -and $previousFingerprint -ne $prometheusConfigFingerprint

$helmArgs = @(
    'upgrade', '--install', 'otel-demo', 'open-telemetry/opentelemetry-demo',
    '--version', $chartVersion,
    '--namespace', 'default',
    '--values', (Join-Path $rootDir 'deploy\otel-demo-values.yaml'),
    '--values', (Join-Path $rootDir 'deploy\alerts.yaml')
)
& $helmExe @helmArgs
if ($LASTEXITCODE -ne 0) { throw 'OpenTelemetry Demo install failed' }

if ($reloadPrometheus) {
    & $kubectlExe rollout restart deployment/prometheus -n default
    if ($LASTEXITCODE -ne 0) { throw 'Prometheus restart failed' }
    & $kubectlExe rollout status deployment/prometheus -n default --timeout=10m
    if ($LASTEXITCODE -ne 0) { throw 'Prometheus did not become ready after loading the updated config' }
}
New-Item -ItemType Directory -Path $prometheusMarkerDir -Force | Out-Null
Set-Content -LiteralPath $prometheusMarker -Value $prometheusConfigFingerprint -NoNewline

& $kubectlExe wait --for=condition=Available deployments --all --namespace default --timeout=20m
if ($LASTEXITCODE -ne 0) { throw 'OpenTelemetry Demo deployments did not become available' }
$statefulSets = @(& $kubectlExe get statefulsets --namespace default -o name)
foreach ($statefulSet in $statefulSets) {
    if (-not $statefulSet) { continue }
    & $kubectlExe rollout status $statefulSet --namespace default --timeout=20m
    if ($LASTEXITCODE -ne 0) { throw "StatefulSet did not become ready: $statefulSet" }
}
$agentStatus = & $kubectlExe get daemonset/otel-collector-agent --namespace default -o json | ConvertFrom-Json
if ($agentStatus.status.numberReady -lt $agentStatus.status.desiredNumberScheduled) {
    Write-Warning ("OpenTelemetry collector agents ready: {0}/{1}; one node agent is degraded, while the gateway, alert, and report path continue." -f $agentStatus.status.numberReady, $agentStatus.status.desiredNumberScheduled)
}

& $helmExe repo add chaos-mesh 'https://charts.chaos-mesh.org' --force-update
if ($LASTEXITCODE -ne 0) { throw 'Chaos Mesh repository setup failed' }
& $helmExe repo update chaos-mesh
if ($LASTEXITCODE -ne 0) { throw 'Chaos Mesh repository update failed' }

& $helmExe upgrade --install chaos-mesh chaos-mesh/chaos-mesh `
    --version $chaosChartVersion `
    --namespace chaos-mesh `
    --create-namespace `
    --values (Join-Path $rootDir 'deploy\chaos-mesh-values.yaml')
if ($LASTEXITCODE -ne 0) { throw 'Chaos Mesh install failed' }

foreach ($workload in @('deployment/chaos-controller-manager', 'deployment/chaos-dashboard', 'daemonset/chaos-daemon')) {
    & $kubectlExe rollout status $workload -n chaos-mesh --timeout=10m
    if ($LASTEXITCODE -ne 0) { throw "Chaos Mesh workload did not finish rolling out: $workload" }
}

$clearDemo = Invoke-RestMethod -Uri 'http://127.0.0.1:9000/demo/reset' -Method Post -TimeoutSec 5
if ($clearDemo.status -ne 'cleared') { throw 'Could not clear the demo investigator page' }

$watcherScript = Join-Path $PSScriptRoot 'watch_status.py'
$pythonCommand = Get-Command python -ErrorAction SilentlyContinue
if ($pythonCommand) {
    $oldWatchers = Get-CimInstance Win32_Process | Where-Object {
        $_.Name -match '^python(w)?\.exe$' -and $_.CommandLine -like "*$watcherScript*"
    }
    foreach ($oldWatcher in $oldWatchers) {
        Stop-Process -Id $oldWatcher.ProcessId -Force -ErrorAction SilentlyContinue
    }
    Start-Process -FilePath $pythonCommand.Source `
        -ArgumentList @('"' + $watcherScript + '"') `
        -WorkingDirectory $rootDir `
        -WindowStyle Hidden
} else {
    Write-Warning 'Python was not found; live Kubernetes readiness cards will stay in checking state.'
}

Write-Output "Frontend: http://localhost:8080"
Write-Output 'Docker investigator report UI: http://localhost:9000'
Write-Output 'Live dashboard: checking kind nodes, demo pods, telemetry, Prometheus, Alertmanager, and Chaos Mesh every 5 seconds.'
Write-Output 'Chaos Mesh: kubectl port-forward -n chaos-mesh svc/chaos-dashboard 2333:2333'
& $kubectlExe get nodes -o wide
