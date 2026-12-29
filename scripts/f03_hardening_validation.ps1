$ErrorActionPreference = 'Continue'
$root = Split-Path $PSScriptRoot -Parent
Set-Location $root
$project = 'f03hard' + [guid]::NewGuid().ToString('N').Substring(0, 10)
$volume = "${project}_postgres_data"
$testImage = "${project}-test:local"
$created = $false
$testImageCreated = $false
$cleanupFailed = $false
$existingVolumePresent = $false

function Compose {
    docker compose --env-file .env.example -p $project @args
    if ($LASTEXITCODE -ne 0) { throw "Compose command failed: $($args -join ' ')" }
}

function RequestStatus($url) {
    try { return (Invoke-WebRequest -UseBasicParsing $url -TimeoutSec 6).StatusCode }
    catch {
        if ($_.Exception.Response) { return [int]$_.Exception.Response.StatusCode }
        return 0
    }
}

function WaitStatus($url, $expected) {
    for ($i = 0; $i -lt 60; $i++) {
        if ((RequestStatus $url) -eq $expected) { return }
        Start-Sleep -Milliseconds 500
    }
    throw "Expected status $expected at $url"
}

function WaitWebContract($url) {
    for ($i = 0; $i -lt 60; $i++) {
        try {
            $response = Invoke-WebRequest -UseBasicParsing $url -TimeoutSec 6
            $text = [regex]::Replace($response.Content, '<!--.*?-->|<[^>]+>', '')
            $text = [System.Net.WebUtility]::HtmlDecode($text)
            if ($response.StatusCode -eq 200 -and $text -match 'Backend readiness:\s*ok') {
                return
            }
        } catch {}
        Start-Sleep -Milliseconds 500
    }
    throw 'Web API-client smoke did not render the typed backend readiness response'
}

try {
    docker volume inspect ai-career-agent_postgres_data 2>$null | Out-Null
    $existingVolumePresent = $LASTEXITCODE -eq 0
    docker volume inspect $volume 2>$null | Out-Null
    if ($LASTEXITCODE -eq 0) { throw 'Generated volume already exists' }
    $env:POSTGRES_DB = 'synthetic_hardened_app_pytest'
    $env:POSTGRES_USER = 'synthetic_hardened'
    $env:POSTGRES_PASSWORD = 'synthetic-only'
    $listeners = @()
    foreach ($name in @('BACKEND_PORT', 'WEB_PORT')) {
        $listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, 0)
        $listener.Start()
        $listeners += $listener
        [Environment]::SetEnvironmentVariable($name, $listener.LocalEndpoint.Port)
    }
    foreach ($listener in $listeners) { $listener.Stop() }
    Write-Output "project=$project"
    Compose config --quiet
    docker build --target test -f apps\backend\Dockerfile -t $testImage .
    if ($LASTEXITCODE -ne 0) { throw 'Backend test image build failed' }
    $testImageCreated = $true
    foreach ($database in @($env:POSTGRES_DB, 'synthetic_hardened_pytest', 'hardening_migration_pytest')) {
        docker run --rm --network none -e "DATABASE_NAME=$database" $testImage python apps/backend/tests/db_safety.py
        if ($LASTEXITCODE -ne 0) { throw 'Test database guard failed' }
    }
    $created = $true
    Compose up --build -d
    $backendUrl = "http://127.0.0.1:$env:BACKEND_PORT"
    WaitStatus "$backendUrl/health/ready" 200
    WaitWebContract "http://127.0.0.1:$env:WEB_PORT"
    Write-Output 'initial_ready=200 web=200 backend_readiness_contract=ok'

    'CREATE DATABASE synthetic_hardened_pytest;' |
        docker compose --env-file .env.example -p $project exec -T db psql -U synthetic_hardened -d synthetic_hardened_app_pytest -v ON_ERROR_STOP=1
    if ($LASTEXITCODE -ne 0) { throw 'Creating isolated pytest database failed' }
    docker run --rm --network "${project}_database" --read-only --cap-drop ALL `
        --security-opt no-new-privileges:true --tmpfs '/tmp:rw,nosuid,nodev,noexec,mode=1777' `
        -e DATABASE_HOST=db -e DATABASE_PORT=5432 -e DATABASE_NAME=synthetic_hardened_pytest `
        -e DATABASE_USER=synthetic_hardened -e DATABASE_PASSWORD=synthetic-only `
        -e PYTHONPATH=/workspace/apps/backend/src `
        $testImage python -m pytest apps/backend/tests -q -s -p no:cacheprovider
    if ($LASTEXITCODE -ne 0) { throw 'Hardened backend tests failed' }
    Write-Output 'hardened_backend_pytest_exit=0'

    foreach ($service in @('db', 'backend', 'web')) {
        $id = (docker compose --env-file .env.example -p $project ps -q $service)
        if ($LASTEXITCODE -ne 0 -or -not $id) { throw "Missing $service" }
        $info = docker inspect $id | ConvertFrom-Json
        $config = $info[0].HostConfig
        if (-not $config.ReadonlyRootfs -or 'ALL' -notin $config.CapDrop -or
            'no-new-privileges:true' -notin $config.SecurityOpt) {
            throw "Hardening settings missing for $service"
        }
        if ($service -ne 'db' -and @($config.CapAdd | Where-Object { $_ }).Count -gt 0) {
            throw "Unexpected added capabilities for $service"
        }
        if ($service -eq 'db' -and (@($config.CapAdd | ForEach-Object { $_ -replace '^CAP_', '' } | Sort-Object) -join ',') -ne 'CHOWN,DAC_OVERRIDE,SETGID,SETUID') {
            throw "Unexpected database capabilities: $($config.CapAdd -join ',')"
        }
        docker exec $id sh -c 'touch /f03-write-probe 2>/dev/null'
        if ($LASTEXITCODE -eq 0) { throw "Root filesystem writable on $service" }
        docker exec $id sh -c 'touch /tmp/f03-write-probe && rm /tmp/f03-write-probe'
        if ($LASTEXITCODE -ne 0) { throw "Temporary filesystem unavailable on $service" }
        $status = docker exec $id cat /proc/1/status | Out-String
        if ($LASTEXITCODE -ne 0 -or $status -notmatch '(?m)^CapEff:\s*0+\s*$' -or
            $status -notmatch '(?m)^NoNewPrivs:\s*1\s*$' -or
            $status -notmatch '(?m)^Uid:\s+[1-9]\d*\s') {
            throw "Unexpected effective runtime privileges for $service"
        }
        Write-Output "hardening=$service readonly=true caps_verified=true effective_caps=0 nonroot=true no_new_privileges=true tmp_writable=true"
    }

    'CREATE TABLE hardening_sentinel (value integer); INSERT INTO hardening_sentinel VALUES (17);' |
        docker compose --env-file .env.example -p $project exec -T db psql -U synthetic_hardened -d synthetic_hardened_app_pytest -v ON_ERROR_STOP=1
    if ($LASTEXITCODE -ne 0) { throw 'Creating isolated sentinel failed' }
    Compose up -d --force-recreate db
    WaitStatus "$backendUrl/health/ready" 200
    $value = 'SELECT value FROM hardening_sentinel;' |
        docker compose --env-file .env.example -p $project exec -T db psql -U synthetic_hardened -d synthetic_hardened_app_pytest -At -v ON_ERROR_STOP=1
    if ($LASTEXITCODE -ne 0 -or $value.Trim() -ne '17') { throw 'Isolated volume sentinel missing' }
    'DROP TABLE hardening_sentinel;' |
        docker compose --env-file .env.example -p $project exec -T db psql -U synthetic_hardened -d synthetic_hardened_app_pytest -v ON_ERROR_STOP=1
    if ($LASTEXITCODE -ne 0) { throw 'Dropping isolated sentinel failed' }
    'CREATE DATABASE hardening_migration_pytest;' |
        docker compose --env-file .env.example -p $project exec -T db psql -U synthetic_hardened -d synthetic_hardened_app_pytest -v ON_ERROR_STOP=1
    if ($LASTEXITCODE -ne 0) { throw 'Creating isolated migration database failed' }
    Write-Output 'isolated_volume_recreation=passed'

    foreach ($step in @('upgrade head', 'upgrade head', 'downgrade base')) {
        $parts = $step -split ' '
        Compose exec -T -w /workspace/apps/backend -e DATABASE_NAME=hardening_migration_pytest backend alembic -c alembic.ini $parts[0] $parts[1]
        $revision = @('SELECT version_num FROM alembic_version;' |
            docker compose --env-file .env.example -p $project exec -T db psql -U synthetic_hardened -d hardening_migration_pytest -At -v ON_ERROR_STOP=1)
        if ($LASTEXITCODE -ne 0) { throw 'Reading isolated migration revision failed' }
        if ($parts[0] -eq 'upgrade' -and (@($revision).Count -ne 1 -or $revision[0] -ne '0c7a2f6b1d4e')) {
            throw 'Unexpected upgrade revision'
        }
        if ($parts[0] -eq 'downgrade' -and @($revision | Where-Object { $_ }).Count -ne 0) {
            throw 'Downgrade did not reach base'
        }
        Write-Output "migration=$step exit=0"
    }
    $count = "SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public' AND table_name <> 'alembic_version';" |
        docker compose --env-file .env.example -p $project exec -T db psql -U synthetic_hardened -d hardening_migration_pytest -At -v ON_ERROR_STOP=1
    if ($LASTEXITCODE -ne 0 -or $count.Trim() -ne '0') { throw 'Unexpected business tables' }
    Write-Output 'migration_business_tables=0'

    Compose stop db
    WaitStatus "$backendUrl/health/live" 200
    WaitStatus "$backendUrl/health/ready" 503
    Write-Output 'outage_live=200 ready=503'
    Compose start db
    WaitStatus "$backendUrl/health/ready" 200
    Write-Output 'recovery_ready=200'
    Write-Output 'hardening_validation=passed'
} catch {
    Write-Output "hardening_validation=failed error=$($_.Exception.Message)"
    docker compose --env-file .env.example -p $project logs --tail 30 db backend web
    exit 1
} finally {
    if ($created) {
        docker compose --env-file .env.example -p $project down 2>&1 | Out-Null
        if ($LASTEXITCODE -ne 0) { Write-Output 'cleanup_compose_failed=true'; $cleanupFailed = $true }
        docker volume rm $volume 2>&1 | Out-Null
        if ($LASTEXITCODE -ne 0) { Write-Output 'cleanup_isolated_volume_failed=true'; $cleanupFailed = $true }
        docker image rm "${project}-backend:latest" "${project}-web:latest" 2>&1 | Out-Null
    }
    if ($testImageCreated) {
        docker image rm $testImage 2>&1 | Out-Null
        if ($LASTEXITCODE -ne 0) { Write-Output 'cleanup_test_image_failed=true'; $cleanupFailed = $true }
    }
    if ($existingVolumePresent) {
        docker volume inspect ai-career-agent_postgres_data --format '{{.Name}}'
        Write-Output "existing_volume_inspect_exit=$LASTEXITCODE"
        if ($LASTEXITCODE -ne 0) { $cleanupFailed = $true }
    } else {
        Write-Output 'existing_volume_absent_before_test=true'
    }
}
if ($cleanupFailed) { exit 1 }
