# Windows replacement for the Makefile.
#
#   .\tasks.ps1 test              # pytest, then vitest
#   .\tasks.ps1 test -k health    # extra args go to pytest
#   .\tasks.ps1 lint              # ruff + mypy (backend), oxlint + tsc (frontend)
#   .\tasks.ps1 format            # ruff format + ruff check --fix
#   .\tasks.ps1 migrate           # alembic upgrade head
#   .\tasks.ps1 run --source all  # python -m jobradar run (CLI arrives in Phase 1)
param(
    [Parameter(Position = 0)][string]$Task,
    [Parameter(ValueFromRemainingArguments = $true)][string[]]$Rest
)

$Backend = Join-Path $PSScriptRoot 'backend'
$Frontend = Join-Path $PSScriptRoot 'frontend'
$Python = Join-Path $Backend '.venv\Scripts\python.exe'

if (-not (Test-Path $Python)) {
    Write-Host 'Backend venv not found. Create it with:'
    Write-Host '  py -3.12 -m venv backend\.venv'
    Write-Host '  backend\.venv\Scripts\python.exe -m pip install -e ".[dev]"   (run from backend\)'
    exit 1
}

# Load .env without overriding variables already set.
$EnvFile = Join-Path $PSScriptRoot '.env'
if (Test-Path $EnvFile) {
    foreach ($line in Get-Content $EnvFile) {
        $line = $line.Trim()
        if ($line -eq '' -or $line.StartsWith('#') -or -not $line.Contains('=')) { continue }
        $key, $value = $line.Split('=', 2)
        $key = $key.Trim()
        if (-not [Environment]::GetEnvironmentVariable($key)) {
            [Environment]::SetEnvironmentVariable($key, $value.Trim())
        }
    }
}

function Invoke-Step {
    param([string]$Exe, [string[]]$Arguments)
    Write-Host "> $Exe $Arguments"
    & $Exe @Arguments
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Step failed with exit code $LASTEXITCODE"
        exit $LASTEXITCODE
    }
}

function Invoke-In {
    param([string]$Dir, [scriptblock]$Block)
    Push-Location $Dir
    try { & $Block } finally { Pop-Location }
}

switch ($Task) {
    'test' {
        Invoke-In $Backend { Invoke-Step $Python (@('-m', 'pytest') + $Rest) }
        Invoke-In $Frontend { Invoke-Step 'npm' @('test') }
    }
    'lint' {
        Invoke-In $Backend {
            Invoke-Step $Python @('-m', 'ruff', 'check', '.')
            Invoke-Step $Python @('-m', 'ruff', 'format', '--check', '.')
            Invoke-Step $Python @('-m', 'mypy', 'jobradar')
        }
        Invoke-In $Frontend {
            Invoke-Step 'npm' @('run', 'lint')
            Invoke-Step 'npx' @('tsc', '-b')
        }
    }
    'format' {
        Invoke-In $Backend {
            Invoke-Step $Python @('-m', 'ruff', 'format', '.')
            Invoke-Step $Python @('-m', 'ruff', 'check', '--fix', '.')
        }
    }
    'migrate' {
        Invoke-In $Backend { Invoke-Step $Python @('-m', 'alembic', 'upgrade', 'head') }
    }
    'run' {
        Invoke-In $Backend { Invoke-Step $Python (@('-m', 'jobradar', 'run') + $Rest) }
    }
    default {
        Write-Host 'Usage: .\tasks.ps1 <task> [args]'
        Write-Host '  test     run pytest (extra args passed through), then vitest'
        Write-Host '  lint     ruff, ruff format --check, mypy, oxlint, tsc'
        Write-Host '  format   ruff format and ruff check --fix'
        Write-Host '  migrate  alembic upgrade head'
        Write-Host '  run      python -m jobradar run (extra args passed through)'
        exit 1
    }
}
