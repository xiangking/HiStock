# Desktop launcher for HiStock.
# Builds the Tauri desktop app and opens it. The desktop app owns the local
# Python backend lifecycle.

param(
    [switch]$BuildOnly,
    [Alias("h")]
    [switch]$Help
)

$ErrorActionPreference = "Stop"

$SCRIPT_DIR = Split-Path -Parent $MyInvocation.MyCommand.Path
$FRONTEND_DIR = Join-Path $SCRIPT_DIR "frontend"
$TARGET_DIR = Join-Path $SCRIPT_DIR ".tauri-target"

function Write-Info($message) { Write-Host "[INFO]  $message" -ForegroundColor Cyan }
function Write-Success($message) { Write-Host "[ OK ]  $message" -ForegroundColor Green }
function Write-Warn($message) { Write-Host "[WARN]  $message" -ForegroundColor Yellow }
function Write-Err($message) { Write-Host "[ERR ]  $message" -ForegroundColor Red }

function Test-CommandExists($command) {
    $null -ne (Get-Command $command -ErrorAction SilentlyContinue)
}

function Ensure-Tool($toolName) {
    if (Test-CommandExists $toolName) {
        try {
            $version = & $toolName --version 2>$null | Select-Object -First 1
            if (-not $version) { $version = "version unknown" }
            Write-Success "$toolName is installed ($version)"
        } catch {
            Write-Success "$toolName is installed"
        }
        return
    }

    Write-Info "Installing $toolName..."

    if ($toolName -eq "bun") {
        powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "irm https://bun.sh/install.ps1 | iex"
        $bunPath = "$env:USERPROFILE\.bun\bin"
        if (Test-Path $bunPath) { $env:Path = "$bunPath;$env:Path" }
    } elseif ($toolName -eq "uv") {
        powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex"
        $possiblePaths = @(
            "$env:USERPROFILE\.cargo\bin",
            "$env:USERPROFILE\.local\bin",
            "$env:LOCALAPPDATA\Programs\uv"
        )
        foreach ($uvPath in $possiblePaths) {
            if (Test-Path $uvPath) {
                $env:Path = "$uvPath;$env:Path"
                break
            }
        }
    } else {
        Write-Err "$toolName is required. Please install it and retry."
        exit 1
    }

    if (-not (Test-CommandExists $toolName)) {
        Write-Err "$toolName installation failed. Please install it manually and retry."
        exit 1
    }
}

function Ensure-Rust {
    if (Test-CommandExists "cargo") {
        $version = & cargo --version 2>$null | Select-Object -First 1
        Write-Success "cargo is installed ($version)"
        return
    }

    Write-Err "Rust/Cargo is required to build the desktop app."
    Write-Err "Install it from https://rustup.rs/ and retry."
    exit 1
}

function Prepare-Dependencies {
    Write-Info "Sync Python dependencies..."
    Push-Location $SCRIPT_DIR
    try {
        & uv sync --group dev
        & uv run python -m histock.server.db.init_db
        Write-Success "Python dependencies ready"
    } finally {
        Pop-Location
    }

    if (-not (Test-Path $FRONTEND_DIR)) {
        Write-Err "Desktop UI directory not found: $FRONTEND_DIR"
        exit 1
    }

    Write-Info "Install desktop UI dependencies..."
    Push-Location $FRONTEND_DIR
    try {
        & bun install
        Write-Success "Desktop UI dependencies ready"
    } finally {
        Pop-Location
    }
}

function Build-Desktop {
    Write-Info "Building HiStock desktop app..."
    Push-Location $FRONTEND_DIR
    try {
        & bun run desktop:build:debug
        Write-Success "Desktop app built"
    } finally {
        Pop-Location
    }
}

function Open-Desktop {
    $exePath = Join-Path $TARGET_DIR "debug\histock.exe"
    if (Test-Path $exePath) {
        Write-Info "Opening $exePath"
        Start-Process -FilePath $exePath
    } else {
        Write-Warn "Desktop app built. Open it from: $TARGET_DIR\debug"
    }
}

function Print-Usage {
    Write-Host @"
Usage: .\start.ps1 [options]

Options:
  -BuildOnly      Build the desktop app without opening it
  -Help, -h       Show help
"@
}

try {
    if ($Help) {
        Print-Usage
        exit 0
    }

    Ensure-Tool "bun"
    Ensure-Tool "uv"
    Ensure-Rust
    Prepare-Dependencies
    Build-Desktop

    if (-not $BuildOnly) {
        Open-Desktop
    }
} catch {
    Write-Err "An error occurred: $_"
    exit 1
}
