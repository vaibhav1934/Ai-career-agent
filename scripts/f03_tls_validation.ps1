$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
Set-Location $root
$project = 'f03tls' + [guid]::NewGuid().ToString('N').Substring(0, 10)
$image = "${project}-runtime:local"
$certVolume = "${project}-certs"
$dbImage = 'postgres:17.12-alpine@sha256:84962f84a57fd2e6333de040999ad81cb6497e10bbf428579955fec06c5db325'
$networkCreated = $false
$volumeCreated = $false
$imageBuilt = $false
$db = $null
$failed = $false
$cleanupFailed = $false

try {
    docker build --target production -f apps\backend\Dockerfile -t $image .
    if ($LASTEXITCODE -ne 0) { throw 'runtime image build failed' }
    $imageBuilt = $true
    docker network create $project | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'network creation failed' }
    $networkCreated = $true
    docker volume create $certVolume | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'synthetic TLS volume creation failed' }
    $volumeCreated = $true
    docker run --rm --user 0:0 --mount "type=volume,source=$certVolume,target=/certs" `
        --entrypoint sh $image -c 'set -eu; openssl req -x509 -newkey rsa:2048 -nodes -days 1 -keyout /certs/server.key -out /certs/server.crt -subj /CN=tls-db -addext subjectAltName=DNS:tls-db >/dev/null 2>&1; chmod 600 /certs/server.key; chmod 644 /certs/server.crt; chown 70:70 /certs/server.key /certs/server.crt'
    if ($LASTEXITCODE -ne 0) { throw 'synthetic certificate generation failed' }
    $db = docker run --rm -d --name "${project}-db" --network $project --network-alias tls-db `
        --read-only --cap-drop ALL --cap-add CHOWN --cap-add DAC_OVERRIDE --cap-add SETGID --cap-add SETUID `
        --security-opt no-new-privileges:true --tmpfs '/tmp:rw,nosuid,nodev,noexec,mode=1777' `
        --tmpfs '/run/postgresql:rw,nosuid,nodev,noexec,mode=1775' `
        -e POSTGRES_DB=synthetic_f03 -e POSTGRES_USER=synthetic_f03 -e POSTGRES_PASSWORD=synthetic-only `
        --tmpfs /var/lib/postgresql/data --mount "type=volume,source=$certVolume,target=/certs,readonly" `
        $dbImage postgres -c ssl=on -c ssl_cert_file=/certs/server.crt -c ssl_key_file=/certs/server.key
    if ($LASTEXITCODE -ne 0) { throw 'TLS database start failed' }
    $ready = $false
    for ($i = 0; $i -lt 40; $i++) {
        docker exec $db pg_isready -U synthetic_f03 -d synthetic_f03 2>$null | Out-Null
        if ($LASTEXITCODE -eq 0) { $ready = $true; break }
        Start-Sleep -Seconds 1
    }
    if (-not $ready) { throw 'TLS database not ready' }
    $probe = Join-Path $PSScriptRoot 'f03_tls_probe.py'
    docker run --rm --network $project --read-only --cap-drop ALL `
        --security-opt no-new-privileges:true --tmpfs '/tmp:rw,nosuid,nodev,noexec,mode=1777' `
        -e DATABASE_HOST=tls-db -e DATABASE_PORT=5432 -e DATABASE_NAME=synthetic_f03 `
        -e DATABASE_USER=synthetic_f03 -e DATABASE_PASSWORD=synthetic-only `
        -e PGSSLMODE=verify-full -e PGSSLROOTCERT=/certs/server.crt `
        -e PYTHONPATH=/workspace/apps/backend/src `
        --mount "type=volume,source=$certVolume,target=/certs,readonly" `
        --mount "type=bind,source=$probe,target=/tmp/f03_tls_probe.py,readonly" `
        $image python /tmp/f03_tls_probe.py
    if ($LASTEXITCODE -ne 0) { throw 'TLS probe failed' }
    Write-Output 'tls_validation=passed'
} catch {
    Write-Output "tls_validation=failed error=$($_.Exception.Message)"
    $failed = $true
} finally {
    if ($db) {
        docker stop -t 10 $db | Out-Null
        if ($LASTEXITCODE -ne 0) { $cleanupFailed = $true }
    }
    if ($networkCreated) {
        docker network rm $project | Out-Null
        if ($LASTEXITCODE -ne 0) { $cleanupFailed = $true }
    }
    if ($volumeCreated) {
        docker volume rm $certVolume | Out-Null
        if ($LASTEXITCODE -ne 0) { $cleanupFailed = $true }
    }
    if ($imageBuilt) {
        docker image rm $image 2>$null | Out-Null
        if ($LASTEXITCODE -ne 0) { $cleanupFailed = $true }
    }
}
if ($failed -or $cleanupFailed) { exit 1 }
