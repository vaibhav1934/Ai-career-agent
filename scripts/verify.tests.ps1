$ErrorActionPreference = 'Stop'
$verifier = Join-Path $PSScriptRoot 'verify.ps1'
$global:VerifyMock = $null

function global:docker {
    $global:LASTEXITCODE = 0
    $command = $args[0]
    $global:VerifyMock.Calls.Add(($args -join ' ')) | Out-Null
    switch ($command) {
        'create' {
            $label = @($args | Where-Object { $_ -like 'verify.run=*' })[0]
            $global:VerifyMock.RunId = $label.Substring('verify.run='.Length)
            return $global:VerifyMock.Id
        }
        'inspect' {
            $mounts = @()
            if ($global:VerifyMock.FailAt -eq 'isolation') {
                $mounts = @(@{ Type = 'volume'; Name = 'synthetic-not-protected' })
            }
            return @(@{
                Id = $global:VerifyMock.Id
                Config = @{ Labels = @{ 'verify.run' = $global:VerifyMock.RunId } }
                Mounts = $mounts
                HostConfig = @{
                    Tmpfs = @{ '/var/lib/postgresql/data' = 'rw,size=256m' }
                    PortBindings = @{ '5432/tcp' = @(@{ HostIp = '127.0.0.1'; HostPort = '' }) }
                }
            }) | ConvertTo-Json -Depth 10 -Compress
        }
        'start' {
            if ($global:VerifyMock.FailAt -eq 'start') { $global:LASTEXITCODE = 1 }
        }
        'port' { return '127.0.0.1:49199' }
        'exec' {
            if ($args[2] -eq 'psql') {
                $index = [array]::IndexOf($args, '-d')
                return $args[$index + 1]
            }
        }
        'rm' {
            if ($global:VerifyMock.FailAt -eq 'cleanup') { $global:LASTEXITCODE = 1 }
            else { return $global:VerifyMock.Id }
        }
        'ps' {
            if ($global:VerifyMock.FailAt -eq 'still-exists') { return $global:VerifyMock.Id }
        }
        default { throw "Unexpected mock docker command: $command" }
    }
}

function global:uv {
    $global:LASTEXITCODE = 0
    $global:VerifyMock.Calls.Add(('uv ' + ($args -join ' '))) | Out-Null
    if ($global:VerifyMock.FailAt -eq 'pytest' -and 'pytest' -in $args) {
        $global:LASTEXITCODE = 23
    }
}

function Assert-True([bool]$Value, [string]$Message) {
    if (-not $Value) { throw $Message }
}

function Test-GateB([string]$FailAt, [bool]$ExpectFailure) {
    $global:VerifyMock = @{
        Id = ('a' * 64)
        RunId = ''
        FailAt = $FailAt
        Calls = [System.Collections.Generic.List[string]]::new()
    }
    $oldDatabase = [Environment]::GetEnvironmentVariable('DATABASE_NAME', 'Process')
    [Environment]::SetEnvironmentVariable('DATABASE_NAME', 'original-synthetic', 'Process')
    try {
        $failed = $false
        try { & $verifier -Mode gate-b -DowngradeTarget '4d7b8e3f012a' }
        catch { $failed = $true }
        Assert-True ($failed -eq $ExpectFailure) "Unexpected gate result for $FailAt"
        $calls = $global:VerifyMock.Calls
        Assert-True (@($calls | Where-Object { $_ -eq "rm -f $($global:VerifyMock.Id)" }).Count -eq 1) "Missing targeted cleanup for $FailAt"
        Assert-True ([Environment]::GetEnvironmentVariable('DATABASE_NAME', 'Process') -eq 'original-synthetic') "Environment was not restored for $FailAt"
        if ($FailAt -eq 'isolation') {
            Assert-True (@($calls | Where-Object { $_ -like 'start *' }).Count -eq 0) 'Unsafe container was started'
        }
        if ($FailAt -eq 'pytest') {
            Assert-True (@($calls | Where-Object { $_ -like '*alembic*' }).Count -eq 0) 'Commands continued after a failed test'
        }
        if ($FailAt -eq 'none') {
            Assert-True (@($calls | Where-Object { $_ -like 'create --pull never *--tmpfs /var/lib/postgresql/data:rw,size=256m*' }).Count -eq 1) 'Disposable container configuration missing'
            Assert-True (@($calls | Where-Object { $_ -like '*alembic -c alembic.ini downgrade 4d7b8e3f012a*' }).Count -eq 1) 'Migration downgrade missing'
            Assert-True (@($calls | Where-Object { $_ -like '*alembic -c alembic.ini upgrade head*' }).Count -eq 3) 'Migration upgrades missing'
            Assert-True (@($calls | Where-Object { $_ -like 'ps -aq --no-trunc*' }).Count -eq 1) 'Container absence was not verified'
        }
        Write-Host "PASS gate-b mock: $FailAt"
    } finally {
        [Environment]::SetEnvironmentVariable('DATABASE_NAME', $oldDatabase, 'Process')
    }
}

try {
    Test-GateB 'none' $false
    Test-GateB 'isolation' $true
    Test-GateB 'start' $true
    Test-GateB 'pytest' $true
    Test-GateB 'cleanup' $true
    Test-GateB 'still-exists' $true
} finally {
    Remove-Item Function:\docker
    Remove-Item Function:\uv
    Remove-Variable -Name VerifyMock -Scope Global
}
