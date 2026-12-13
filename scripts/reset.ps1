$ErrorActionPreference = 'Stop'

$rootDir = Split-Path -Parent $PSScriptRoot
$kubectlExe = Join-Path $env:ProgramFiles 'Docker\Docker\resources\bin\kubectl.exe'
if (-not (Test-Path -LiteralPath $kubectlExe)) {
    $kubectlCommand = Get-Command kubectl -ErrorAction SilentlyContinue
    if ($kubectlCommand) { $kubectlExe = $kubectlCommand.Source }
    else { throw 'kubectl was not found; start the cluster with scripts/up.sh first' }
}

& $kubectlExe config use-context 'kind-code-redd' | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'Could not select kind-code-redd context' }

$scenarioFiles = @(
    'S06-network-latency.yaml',
    'S07-network-partition.yaml',
    'S14-payment-pod-failure.yaml',
    'B03-stress-time.yaml'
)
foreach ($file in $scenarioFiles) {
    & $kubectlExe delete --filename (Join-Path $rootDir "scenarios\$file") --ignore-not-found
    if ($LASTEXITCODE -ne 0) { throw "Failed to remove scenario file $file" }
}

foreach ($deployment in @('checkout', 'payment')) {
    & $kubectlExe rollout restart "deployment/$deployment" --namespace default
    if ($LASTEXITCODE -ne 0) { throw "Failed to restart deployment $deployment" }
    & $kubectlExe rollout status "deployment/$deployment" --namespace default --timeout=3m
    if ($LASTEXITCODE -ne 0) { throw "Deployment $deployment did not recover" }
}

& $kubectlExe wait --for=condition=Available deployments --all --namespace default --timeout=20m
if ($LASTEXITCODE -ne 0) { throw 'Demo deployments did not return to Available state' }
$statefulSets = @(& $kubectlExe get statefulsets --namespace default -o name)
foreach ($statefulSet in $statefulSets) {
    if (-not $statefulSet) { continue }
    & $kubectlExe rollout status $statefulSet --namespace default --timeout=20m
    if ($LASTEXITCODE -ne 0) { throw "StatefulSet did not recover: $statefulSet" }
}
$agentStatus = & $kubectlExe get daemonset/otel-collector-agent --namespace default -o json | ConvertFrom-Json
if ($agentStatus.status.numberReady -lt $agentStatus.status.desiredNumberScheduled) {
    Write-Warning ("OpenTelemetry collector agents ready: {0}/{1}; the remaining report pipeline is available." -f $agentStatus.status.numberReady, $agentStatus.status.desiredNumberScheduled)
}
try {
    Invoke-RestMethod -Uri 'http://127.0.0.1:9000/demo/recovered' -Method Post -TimeoutSec 3 | Out-Null
} catch {
    Write-Warning 'Cluster reset succeeded, but the investigator could not record the recovery event.'
}
Write-Output 'Chaos experiments removed; demo deployments and stateful services are recovered.'
