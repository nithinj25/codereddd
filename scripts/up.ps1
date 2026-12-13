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

$python = Get-Command python -ErrorAction SilentlyContinue
if (-not $python) { throw 'Python 3 is required to run scripts/alert_receiver.py' }
$receiverScript = Join-Path $PSScriptRoot 'alert_receiver.py'
$receiverReady = $false
try {
    $health = Invoke-RestMethod -Uri 'http://127.0.0.1:9000/healthz' -TimeoutSec 2
    $receiverReady = $health.service -eq 'code-redd-demo-investigator'
} catch {
    $receiverReady = $false
}
if (-not $receiverReady) {
    $oldReceivers = Get-CimInstance Win32_Process | Where-Object {
        $_.Name -match '^python(w)?\.exe$' -and $_.CommandLine -like "*$receiverScript*"
    }
    foreach ($oldReceiver in $oldReceivers) {
        Stop-Process -Id $oldReceiver.ProcessId -Force -ErrorAction SilentlyContinue
    }
    $receiverLogDir = Join-Path $env:TEMP 'code-redd'
    New-Item -ItemType Directory -Path $receiverLogDir -Force | Out-Null
    $stdoutLog = Join-Path $receiverLogDir 'alert-receiver.log'
    $stderrLog = Join-Path $receiverLogDir 'alert-receiver-error.log'
    $receiverArgs = '-u "{0}" --host 0.0.0.0 --port 9000' -f $receiverScript
    Start-Process -FilePath $python.Source -ArgumentList $receiverArgs -WindowStyle Hidden `
        -RedirectStandardOutput $stdoutLog -RedirectStandardError $stderrLog | Out-Null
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
    if (-not $receiverReady) {
        throw "Alert receiver did not start on port 9000. Check $stderrLog"
    }
}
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

& $kubectlExe wait --for=condition=Ready pods --all --timeout=20m
if ($LASTEXITCODE -ne 0) { throw 'OpenTelemetry Demo pods did not become ready' }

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

Write-Output "Frontend: http://localhost:8080"
Write-Output 'Demo investigator: http://localhost:9000'
Write-Output 'Chaos Mesh: kubectl port-forward -n chaos-mesh svc/chaos-dashboard 2333:2333'
& $kubectlExe get nodes -o wide
