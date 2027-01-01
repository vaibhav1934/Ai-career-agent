param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('baseline', 'gate-a', 'gate-b', 'audit', 'secrets', 'all')]
    [string]$Mode,
    [string]$ExpectedBranch,
    [string]$ExpectedHead,
    [string]$ExpectedMain,
    [string]$BaseRef = 'main',
    [string]$DowngradeTarget
)

$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$postgresImage = 'docker.io/library/postgres:17.12-alpine@sha256:84962f84a57fd2e6333de040999ad81cb6497e10bbf428579955fec06c5db325'
$scannerImage = 'ghcr.io/trufflesecurity/trufflehog@sha256:690ced359cf0dbb746e191ec3e418e0624aeb7af919944128137ce5220e0bdbf'
$protectedRef = 'preserve/quality-tooling-worktree-2026-12-29'
$protectedHead = 'd770046e4a98e08d6b216acc4d94d2afcf218ac9'
$savedEnvironment = @{}
$originalLocation = Get-Location

function Set-TemporaryEnvironment([string]$Name, [string]$Value) {
    if (-not $savedEnvironment.ContainsKey($Name)) {
        $savedEnvironment[$Name] = [Environment]::GetEnvironmentVariable($Name, 'Process')
    }
    [Environment]::SetEnvironmentVariable($Name, $Value, 'Process')
}

function Invoke-Checked {
    param([string]$Program, [string[]]$Arguments, [string]$Label, [switch]$Quiet)
    Write-Host "Running $Label"
    Get-Command $Program -ErrorAction Stop | Out-Null
    $previousPreference = $ErrorActionPreference
    try {
        $ErrorActionPreference = 'Continue'
        $global:LASTEXITCODE = 0
        if ($Quiet) {
            $result = @(& $Program @Arguments 2>$null)
        } else {
            $result = @(& $Program @Arguments 2>&1)
        }
        $code = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $previousPreference
    }
    if ($code -ne 0) {
        throw "$Label failed (exit $code); command output withheld"
    }
    if (-not $Quiet) {
        foreach ($line in $result) { Write-Host $line }
    }
    return $result
}

function Read-Git([string[]]$Arguments, [string]$Label) {
    $result = @(Invoke-Checked 'git' $Arguments $Label -Quiet)
    return $result
}

function Assert-Clean {
    $status = @(Read-Git @('status', '--porcelain=v1', '--untracked-files=all') 'git status')
    if ($status.Count -ne 0) { throw 'Worktree is not clean' }
}

function Test-Baseline {
    $branch = @(Read-Git @('branch', '--show-current') 'current branch')[0]
    $head = @(Read-Git @('rev-parse', '--verify', 'HEAD^{commit}') 'HEAD')[0]
    $main = @(Read-Git @('rev-parse', '--verify', 'main^{commit}') 'main')[0]
    $preserved = @(Read-Git @('rev-parse', '--verify', "${protectedRef}^{commit}") 'protected ref')[0]
    Assert-Clean
    if ($preserved -ne $protectedHead) { throw 'Protected ref differs from expected commit' }
    foreach ($check in @(
        @('branch', $branch, $ExpectedBranch),
        @('HEAD', $head, $ExpectedHead),
        @('main', $main, $ExpectedMain)
    )) {
        if ($check[2]) {
            if ($check[1] -ne $check[2]) { throw "Baseline $($check[0]) mismatch" }
            Write-Host "$($check[0])=$($check[1]) verified"
        } else {
            Write-Host "$($check[0])=$($check[1]) expectation not supplied"
        }
    }
    Write-Host 'Baseline clean; protected ref verified'
}

function Get-Pnpm {
    $package = Join-Path $root 'node_modules\.verify-tools\node_modules\pnpm\package.json'
    $executable = Join-Path $root 'node_modules\.verify-tools\node_modules\pnpm\pnpm.exe'
    if (-not (Test-Path -LiteralPath $package) -or -not (Test-Path -LiteralPath $executable)) {
        throw 'Project-local pnpm 12.31.0 missing at node_modules\.verify-tools; install explicitly before running this gate'
    }
    $metadata = Get-Content -LiteralPath $package -Raw | ConvertFrom-Json
    if ($metadata.version -ne '12.31.0') { throw 'Project-local pnpm version mismatch' }
    $actual = @(Invoke-Checked $executable @('--version') 'pnpm version' -Quiet)
    if ($actual.Count -ne 1 -or $actual[0] -ne '12.31.0') { throw 'pnpm executable version mismatch' }
    return $executable
}

function Set-OfflineEnvironment {
    Set-TemporaryEnvironment 'UV_OFFLINE' '1'
    Set-TemporaryEnvironment 'UV_NO_SYNC' '1'
    Set-TemporaryEnvironment 'npm_config_offline' 'true'
    Set-TemporaryEnvironment 'COREPACK_ENABLE_NETWORK' '0'
    Set-TemporaryEnvironment 'NEXT_TELEMETRY_DISABLED' '1'
    Set-TemporaryEnvironment 'PYTHONPATH' (Join-Path $root 'apps\backend\src')
    Set-TemporaryEnvironment 'DATABASE_NAME' 'verify_offline_pytest'
    Set-TemporaryEnvironment 'DATABASE_USER' 'verify_offline'
    Set-TemporaryEnvironment 'DATABASE_PASSWORD' 'synthetic-offline-only'
}

function Invoke-GateA {
    $pnpm = Get-Pnpm
    Set-OfflineEnvironment
    Invoke-Checked 'uv' @('lock', '--check', '--offline') 'uv lock --check' | Out-Null
    Invoke-Checked 'uv' @('run', '--locked', '--no-sync', 'ruff', 'check', 'apps\backend\src', 'apps\backend\tests') 'Ruff lint' | Out-Null
    Invoke-Checked 'uv' @('run', '--locked', '--no-sync', 'ruff', 'format', '--check', 'apps\backend\src', 'apps\backend\tests') 'Ruff format' | Out-Null
    Invoke-Checked 'uv' @('run', '--locked', '--no-sync', 'mypy', 'apps\backend\src', 'apps\backend\tests') 'Mypy' | Out-Null
    Invoke-Checked 'uv' @('run', '--locked', '--no-sync', 'pytest', 'apps\backend\tests\test_greenhouse.py', 'apps\backend\tests\test_job_catalog_domain.py', 'apps\backend\tests\test_profile_domain.py', 'apps\backend\tests\test_job_matching_domain.py', 'apps\backend\tests\test_resume_generation_domain.py', 'apps\backend\tests\test_database_safety.py', 'apps\backend\tests\test_request_logging.py', '-k', 'not test_confirmed_query_excludes_unconfirmed_and_other_owners') 'Offline backend unit tests' | Out-Null
    Invoke-Checked $pnpm @('api:check') 'API contract check' | Out-Null
    foreach ($script in @('lint', 'typecheck')) {
        Invoke-Checked $pnpm @('--filter', 'career-agent-web', $script) "Web $script" | Out-Null
    }
    $nextEnv = Join-Path $root 'apps\web\next-env.d.ts'
    $originalBytes = [System.IO.File]::ReadAllBytes($nextEnv)
    $originalText = [System.Text.Encoding]::UTF8.GetString($originalBytes)
    $buildText = $originalText.Replace('./.next/dev/types/routes.d.ts', './.next/types/routes.d.ts').Replace('./.next/dev/types/root-params.d.ts', './.next/types/root-params.d.ts')
    try {
        Invoke-Checked $pnpm @('--filter', 'career-agent-web', 'exec', 'next', 'build') 'Web production build' | Out-Null
    } finally {
        $currentText = [System.IO.File]::ReadAllText($nextEnv)
        if ($currentText -ne $originalText) {
            if ($currentText -ne $buildText) { throw 'Unexpected next-env.d.ts change; preserving it for inspection' }
            [System.IO.File]::WriteAllBytes($nextEnv, $originalBytes)
        }
    }
    foreach ($script in @('test', 'test:readiness')) {
        Invoke-Checked $pnpm @('--filter', 'career-agent-web', $script) "Web $script" | Out-Null
    }
}

function Invoke-Audit {
    $pnpm = Get-Pnpm
    Set-TemporaryEnvironment 'UV_OFFLINE' $null
    Set-TemporaryEnvironment 'UV_NO_SYNC' '1'
    Set-TemporaryEnvironment 'npm_config_offline' 'false'
    Invoke-Checked 'uv' @('audit', '--locked', '--preview-features', 'audit-command') 'uv audit' | Out-Null
    Invoke-Checked $pnpm @('audit', '--recursive', '--audit-level=low') 'pnpm audit' | Out-Null
}

function Invoke-GateB {
    $runId = [guid]::NewGuid().ToString('N')
    $name = "verify-$runId"
    $cidFile = Join-Path ([System.IO.Path]::GetTempPath()) "$name.cid"
    $id = $null
    $createAttempted = $false
    $failure = $null
    $cleanupFailure = $null
    try {
        Set-TemporaryEnvironment 'UV_OFFLINE' '1'
        Set-TemporaryEnvironment 'UV_NO_SYNC' '1'
        foreach ($entry in Get-ChildItem Env:) {
            if ($entry.Name -match '^(PG|DATABASE_)') { Set-TemporaryEnvironment $entry.Name $null }
        }
        $password = [guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N')
        $createAttempted = $true
        $created = @(Invoke-Checked 'docker' @(
            'create', '--pull', 'never', '--cidfile', $cidFile, '--name', $name,
            '--label', "verify.run=$runId", '--tmpfs', '/var/lib/postgresql/data:rw,size=256m',
            '-p', '127.0.0.1::5432', '-e', 'POSTGRES_USER=verify', '-e', "POSTGRES_PASSWORD=$password",
            '-e', 'POSTGRES_DB=verify_suite_pytest', $postgresImage
        ) 'create disposable PostgreSQL' -Quiet)
        if ($created.Count -ne 1 -or $created[0] -notmatch '^[0-9a-f]{64}$') {
            throw 'Docker returned an invalid container ID'
        }
        $id = [string]$created[0]
        $raw = @(Invoke-Checked 'docker' @('inspect', $id) 'inspect disposable PostgreSQL' -Quiet)
        $inspection = ($raw -join "`n") | ConvertFrom-Json
        $container = @($inspection)[0]
        $ports = @($container.HostConfig.PortBindings.'5432/tcp')
        if ($container.Id -ne $id -or $container.Config.Labels.'verify.run' -ne $runId -or
            @($container.Mounts).Count -ne 0 -or
            -not $container.HostConfig.Tmpfs.'/var/lib/postgresql/data' -or
            $ports.Count -ne 1 -or $ports[0].HostIp -ne '127.0.0.1') {
            throw 'Disposable PostgreSQL isolation verification failed'
        }
        Invoke-Checked 'docker' @('start', $id) 'start disposable PostgreSQL' | Out-Null
        $binding = @(Invoke-Checked 'docker' @('port', $id, '5432/tcp') 'inspect loopback port' -Quiet)
        if ($binding.Count -ne 1 -or $binding[0] -notmatch '^127\.0\.0\.1:(\d+)$') {
            throw 'Disposable PostgreSQL port is not loopback-only'
        }
        $port = $Matches[1]
        $ready = $false
        for ($i = 0; $i -lt 30; $i++) {
            try {
                Invoke-Checked 'docker' @('exec', $id, 'pg_isready', '-U', 'verify', '-d', 'verify_suite_pytest') 'PostgreSQL readiness' -Quiet | Out-Null
                $ready = $true
                break
            } catch {
                Start-Sleep -Seconds 1
            }
        }
        if (-not $ready) { throw 'Disposable PostgreSQL did not become ready' }
        Invoke-Checked 'docker' @('exec', $id, 'createdb', '-U', 'verify', 'verify_migration_pytest') 'create isolated migration database' | Out-Null
        Set-TemporaryEnvironment 'APP_ENV' 'test'
        Set-TemporaryEnvironment 'DATABASE_HOST' '127.0.0.1'
        Set-TemporaryEnvironment 'DATABASE_PORT' $port
        Set-TemporaryEnvironment 'DATABASE_USER' 'verify'
        Set-TemporaryEnvironment 'DATABASE_PASSWORD' $password
        Set-TemporaryEnvironment 'OIDC_TRANSACTION_ENCRYPTION_KEY' 'AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA='
        Set-TemporaryEnvironment 'AUTH_RATE_LIMIT_HMAC_KEY' 'synthetic-pytest-only-rate-limit-key'
        Set-TemporaryEnvironment 'PYTHONPATH' (Join-Path $root 'apps\backend\src')
        foreach ($database in @('verify_suite_pytest', 'verify_migration_pytest')) {
            Set-TemporaryEnvironment 'DATABASE_NAME' $database
            Invoke-Checked 'uv' @('run', '--locked', '--no-sync', 'python', 'apps\backend\tests\db_safety.py') "database guard $database" | Out-Null
            $actual = @(Invoke-Checked 'docker' @('exec', $id, 'psql', '-U', 'verify', '-d', $database, '-At', '-v', 'ON_ERROR_STOP=1', '-c', 'SELECT current_database()') "verify database $database" -Quiet)
            if ($actual.Count -ne 1 -or $actual[0] -ne $database) { throw 'Database identity mismatch' }
        }
        Set-TemporaryEnvironment 'DATABASE_NAME' 'verify_suite_pytest'
        Invoke-Checked 'uv' @('run', '--locked', '--no-sync', 'pytest', 'apps\backend\tests') 'full backend tests' | Out-Null
        Set-TemporaryEnvironment 'DATABASE_NAME' 'verify_migration_pytest'
        Push-Location (Join-Path $root 'apps\backend')
        try {
            foreach ($step in @('upgrade', 'upgrade')) {
                Invoke-Checked 'uv' @('run', '--locked', '--no-sync', 'alembic', '-c', 'alembic.ini', $step, 'head') 'Alembic upgrade head' | Out-Null
            }
            if ($DowngradeTarget) {
                if ($DowngradeTarget -notmatch '^[A-Za-z0-9_]+$') { throw 'Invalid downgrade target' }
                Invoke-Checked 'uv' @('run', '--locked', '--no-sync', 'alembic', '-c', 'alembic.ini', 'downgrade', $DowngradeTarget) 'Alembic downgrade' | Out-Null
            } else {
                Write-Host 'Target-specific downgrade not requested'
            }
            Invoke-Checked 'uv' @('run', '--locked', '--no-sync', 'alembic', '-c', 'alembic.ini', 'upgrade', 'head') 'Alembic re-upgrade' | Out-Null
        } finally {
            Pop-Location
        }
    } catch {
        $failure = $_
    } finally {
        if (-not $id -and (Test-Path -LiteralPath $cidFile)) {
            $candidate = (Get-Content -LiteralPath $cidFile -Raw).Trim()
            if ($candidate -match '^[0-9a-f]{64}$') {
                try {
                    $label = @(Invoke-Checked 'docker' @('inspect', '--format', '{{index .Config.Labels "verify.run"}}', $candidate) 'verify cleanup ownership' -Quiet)
                    if ($label.Count -eq 1 -and $label[0] -eq $runId) { $id = $candidate }
                    else { $cleanupFailure = 'Container ownership could not be verified' }
                } catch { $cleanupFailure = 'Container ownership inspection failed' }
            } else { $cleanupFailure = 'Invalid cleanup container ID' }
        }
        if ($id) {
            try {
                Invoke-Checked 'docker' @('rm', '-f', $id) 'remove disposable PostgreSQL' | Out-Null
                $remaining = @(Invoke-Checked 'docker' @('ps', '-aq', '--no-trunc', '--filter', "id=$id") 'verify container absence' -Quiet)
                if ($remaining.Count -ne 0) { throw 'Disposable PostgreSQL still exists' }
            } catch { $cleanupFailure = 'Disposable PostgreSQL cleanup failed' }
        } elseif ($createAttempted -and -not $cleanupFailure) {
            $cleanupFailure = "Container creation outcome unknown; inspect run label verify.run=$runId"
        }
        if (Test-Path -LiteralPath $cidFile) { Remove-Item -LiteralPath $cidFile -Force }
    }
    if ($cleanupFailure) {
        Write-Warning "$cleanupFailure; container ID: $id"
        if (-not $failure) { throw $cleanupFailure }
    }
    if ($failure) { throw $failure }
}

function Invoke-Secrets {
    Assert-Clean
    $shallow = @(Read-Git @('rev-parse', '--is-shallow-repository') 'check repository history')
    if ($shallow.Count -ne 1 -or $shallow[0] -ne 'false') { throw 'Secret scan requires complete history' }
    $base = @(Read-Git @('rev-parse', '--verify', '--end-of-options', "${BaseRef}^{commit}") 'resolve scan base')[0]
    $head = @(Read-Git @('rev-parse', '--verify', 'HEAD^{commit}') 'resolve scan HEAD')[0]
    Invoke-Checked 'git' @('merge-base', '--is-ancestor', $base, $head) 'verify scan ancestry' -Quiet | Out-Null
    $count = @(Read-Git @('rev-list', '--count', "$base..$head") 'count scan commits')
    if ($count.Count -ne 1 -or [int]$count[0] -le 0) { throw 'Secret scan range is empty' }
    $mount = "type=bind,source=$root,target=/repo,readonly"
    $records = @(Invoke-Checked 'docker' @(
        'run', '--rm', '--pull', 'never', '--network', 'none', '--read-only', '--cap-drop', 'ALL',
        '--security-opt', 'no-new-privileges', '--tmpfs', '/tmp:rw,nosuid,nodev,noexec,size=512m',
        '--env', 'HOME=/tmp', '--env', 'TMPDIR=/tmp', '--mount', $mount, '--workdir', '/repo',
        $scannerImage, 'git', 'file:///repo', '--branch', $head, '--since-commit', $base,
        '--no-update', '--no-verification', '--fail', '--fail-on-scan-errors', '--json'
    ) 'offline TruffleHog scan' -Quiet)
    if ($records.Count -ne 0) { throw 'Secret scan returned records; output withheld' }
    Write-Host "Secret scan passed: $base..$head, zero records"
}

try {
    Set-Location $root
    switch ($Mode) {
        'baseline' { Test-Baseline }
        'gate-a' { Invoke-GateA }
        'gate-b' { Invoke-GateB }
        'audit' { Invoke-Audit }
        'secrets' { Invoke-Secrets }
        'all' {
            Test-Baseline
            Invoke-GateA
            Invoke-Audit
            Invoke-GateB
            Invoke-Secrets
        }
    }
} finally {
    foreach ($name in $savedEnvironment.Keys) {
        [Environment]::SetEnvironmentVariable($name, $savedEnvironment[$name], 'Process')
    }
    Set-Location $originalLocation
}
