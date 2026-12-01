# Install the python runtime and the libraries in requirements.txt into the running Piston
# container. Idempotent: rerun it after changing requirements.txt. Both live in the
# piston_packages volume, so they survive container restarts; jobs themselves get no network.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File docker/piston/install-packages.ps1

param(
    [string]$Container = "piston_api",
    [string]$PistonUrl = $(if ($env:PISTON_URL) { $env:PISTON_URL } else { "http://127.0.0.1:2000" })
)

$ErrorActionPreference = "Stop"
$runtime = "/piston/packages/python/3.12.0"

$runtimes = Invoke-RestMethod "$PistonUrl/api/v2/runtimes"
if (-not ($runtimes | Where-Object { $_.language -eq "python" -and $_.version -eq "3.12.0" })) {
    Write-Host "Installing the python 3.12.0 runtime (~30 s)..."
    Invoke-RestMethod -Method Post -ContentType "application/json" `
        -Body '{"language":"python","version":"3.12.0"}' "$PistonUrl/api/v2/packages" | Out-Null
}

# Not /tmp: it is a tmpfs mount in docker-compose.yml, which `docker cp` cannot see into.
$target = "/piston/requirements.txt"
$requirements = Join-Path $PSScriptRoot "requirements.txt"
docker cp $requirements "${Container}:$target"
if ($LASTEXITCODE -ne 0) { throw "docker cp failed; is the $Container container running?" }

Write-Host "Installing requirements.txt into $runtime ..."
docker exec $Container "$runtime/bin/python3" -m pip install --no-cache-dir --disable-pip-version-check `
    --root-user-action=ignore -r $target
if ($LASTEXITCODE -ne 0) { throw "pip install failed" }

Write-Host "Done. Restart the backend; it logs a warning if EXECUTOR_PACKAGES names anything Piston cannot import."
