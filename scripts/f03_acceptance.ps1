$ErrorActionPreference = 'Continue'
$root = Split-Path $PSScriptRoot -Parent
Set-Location $root
$project = 'f03accept' + [guid]::NewGuid().ToString('N').Substring(0, 10)
$image = "${project}-runtime:local"
$dbImage = 'postgres:17.12-alpine@sha256:84962f84a57fd2e6333de040999ad81cb6497e10bbf428579955fec06c5db325'
$serverScript = Join-Path $PSScriptRoot 'f03_acceptance_server.py'
$clientScript = Join-Path $PSScriptRoot 'f03_acceptance_client.py'
$db = $null
$backend = $null
$paused = $false
$functionalFailures = 0
$timingFailures = 0
$cleanupFailures = 0
$networkCreated = $false
$imageBuilt = $false
$existingVolumePresent = $false

function Wait-Ready($url) {
    for ($retry = 0; $retry -lt 40; $retry++) {
        try {
            $response = Invoke-RestMethod "$url/health/ready" -TimeoutSec 5
            if ($response.status -eq 'ok') { return $true }
        } catch {}
        Start-Sleep -Milliseconds 250
    }
    return $false
}

try {
    Write-Output "project=$project"
    docker volume inspect ai-career-agent_postgres_data 2>$null | Out-Null
    $existingVolumePresent = $LASTEXITCODE -eq 0
    docker build --target production -f apps\backend\Dockerfile -t $image .
    if ($LASTEXITCODE -ne 0) { throw 'runtime image build failed' }
    $imageBuilt = $true
    docker network create $project | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'isolated network creation failed' }
    $networkCreated = $true
    $db = docker run --rm -d --name "${project}-db" --network $project --network-alias db `
        --read-only --cap-drop ALL --cap-add CHOWN --cap-add DAC_OVERRIDE --cap-add SETGID --cap-add SETUID `
        --security-opt no-new-privileges:true `
        --tmpfs '/tmp:rw,nosuid,nodev,noexec,mode=1777' `
        --tmpfs '/run/postgresql:rw,nosuid,nodev,noexec,mode=1775' `
        -e POSTGRES_DB=synthetic_f03 -e POSTGRES_USER=synthetic_f03 `
        -e POSTGRES_PASSWORD=synthetic-only --tmpfs /var/lib/postgresql/data $dbImage
    if ($LASTEXITCODE -ne 0) { throw 'isolated database startup failed' }
    $ready = $false
    for ($retry = 0; $retry -lt 40; $retry++) {
        docker exec $db pg_isready -U synthetic_f03 -d synthetic_f03 2>$null | Out-Null
        if ($LASTEXITCODE -eq 0) { $ready = $true; break }
        Start-Sleep -Seconds 1
    }
    if (-not $ready) { throw 'isolated database did not become ready' }
    $backend = docker run -d --name "${project}-backend" --network $project `
        --read-only --cap-drop ALL --security-opt no-new-privileges:true `
        --tmpfs '/tmp:rw,nosuid,nodev,noexec,mode=1777' `
        -p '127.0.0.1::8000' -e DATABASE_HOST=db -e DATABASE_PORT=5432 `
        -e DATABASE_NAME=synthetic_f03 -e DATABASE_USER=synthetic_f03 `
        -e DATABASE_PASSWORD=synthetic-only -e PYTHONPATH=/workspace/apps/backend/src `
        --mount "type=bind,source=$serverScript,target=/tmp/f03_acceptance_server.py,readonly" `
        $image python /tmp/f03_acceptance_server.py
    if ($LASTEXITCODE -ne 0) { throw 'instrumented backend startup failed' }
    $mapping = docker port $backend 8000/tcp
    if ($LASTEXITCODE -ne 0 -or -not $mapping) { throw 'backend host port unavailable' }
    $port = ($mapping -split ':')[-1]
    $url = "http://127.0.0.1:$port"
    if (-not (Wait-Ready $url)) { throw 'instrumented backend not ready' }

    foreach ($mode in @('cold', 'warm')) {
        foreach ($origin in @('windows', 'docker')) {
            for ($cycle = 1; $cycle -le 5; $cycle++) {
                docker pause $db | Out-Null
                if ($LASTEXITCODE -ne 0) { throw 'database pause failed' }
                $paused = $true
                if ($origin -eq 'windows') {
                    & .\.venv\Scripts\python.exe $clientScript 127.0.0.1 $port $mode $cycle $origin
                } else {
                    docker run --rm --network $project `
                        --mount "type=bind,source=$clientScript,target=/tmp/f03_acceptance_client.py,readonly" `
                        $image python /tmp/f03_acceptance_client.py "${project}-backend" 8000 $mode $cycle $origin
                }
                $measureExit = $LASTEXITCODE
                Write-Output "cycle_exit origin=$origin mode=$mode cycle=$cycle exit=$measureExit"
                if ($measureExit -eq 2) { $timingFailures++ }
                elseif ($measureExit -ne 0) { $functionalFailures++ }
                docker unpause $db | Out-Null
                if ($LASTEXITCODE -ne 0) { throw 'database unpause failed' }
                $paused = $false
                if (-not (Wait-Ready $url)) { throw 'readiness did not recover' }
                $metrics = Invoke-RestMethod "$url/__metrics"
                Write-Output "recovery origin=$origin mode=$mode cycle=$cycle ready=200 active=$($metrics.active) checked_out=$($metrics.checked_out) peak=$($metrics.peak)"
                if ($metrics.active -ne 0 -or $metrics.checked_out -ne 0 -or $metrics.peak -ne 1) {
                    $functionalFailures++
                }
            }
        }
    }
    $logs = docker logs $backend 2>&1 | Out-String
    $unretrieved = $logs -match 'exception was never retrieved'
    Write-Output "unretrieved_future_exception=$unretrieved"
    if ($unretrieved) { $functionalFailures++ }
} catch {
    Write-Output "acceptance_error=$($_.Exception.Message)"
    $functionalFailures++
} finally {
    if ($paused -and $db) {
        docker unpause $db 2>$null | Out-Null
        if ($LASTEXITCODE -ne 0) { Write-Output 'cleanup_unpause_failed=true'; $cleanupFailures++ }
    }
    if ($backend) {
        docker stop -t 5 $backend 2>$null | Out-Null
        if ($LASTEXITCODE -ne 0) { Write-Output 'cleanup_backend_stop_failed=true'; $cleanupFailures++ }
        docker rm $backend 2>$null | Out-Null
        if ($LASTEXITCODE -ne 0) { Write-Output 'cleanup_backend_remove_failed=true'; $cleanupFailures++ }
    }
    if ($db) {
        docker stop -t 10 $db 2>$null | Out-Null
        if ($LASTEXITCODE -ne 0) { Write-Output 'cleanup_db_stop_failed=true'; $cleanupFailures++ }
    }
    if ($networkCreated) {
        docker network rm $project 2>$null | Out-Null
        if ($LASTEXITCODE -ne 0) { Write-Output 'cleanup_network_failed=true'; $cleanupFailures++ }
    }
    if ($imageBuilt) {
        docker image rm $image 2>$null | Out-Null
        if ($LASTEXITCODE -ne 0) { Write-Output 'cleanup_image_failed=true'; $cleanupFailures++ }
    }
    if ($existingVolumePresent) {
        docker volume inspect ai-career-agent_postgres_data --format '{{.Name}}'
        Write-Output "existing_volume_inspect_exit=$LASTEXITCODE"
        if ($LASTEXITCODE -ne 0) { $cleanupFailures++ }
    }
}
Write-Output "functional_failures=$functionalFailures timing_failures=$timingFailures cleanup_failures=$cleanupFailures"
if ($functionalFailures -ne 0 -or $cleanupFailures -ne 0) { exit 1 }
if ($timingFailures -ne 0) { exit 2 }
exit 0
