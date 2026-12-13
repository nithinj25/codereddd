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

& $kubectlExe wait --for=condition=Ready pods --all --namespace default --timeout=20m
if ($LASTEXITCODE -ne 0) { throw 'Demo pods did not return to Ready state' }
Write-Output 'Chaos experiments removed; all demo pods are Ready.'
