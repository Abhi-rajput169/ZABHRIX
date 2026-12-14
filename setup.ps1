# ZABHRIX project structure setup
# Run this script from inside your existing ZABHRIX project folder.

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path

$directories = @(
    "backend",
    "backend/app",
    "backend/app/api",
    "backend/app/api/v1",
    "backend/app/core",
    "backend/app/db",
    "backend/app/models",
    "backend/app/schemas",
    "backend/app/services",
    "backend/app/workers",
    "backend/app/integrations",
    "backend/migrations",
    "backend/tests",
    "frontend",
    "infrastructure/docker",
    "docs/architecture",
    "docs/database",
    "docs/api",
    "scripts"
)

foreach ($directory in $directories) {
    $path = Join-Path $ProjectRoot $directory
    New-Item -ItemType Directory -Path $path -Force | Out-Null
}

$files = @(
    "backend/app/main.py",
    "backend/requirements.txt",
    "backend/.env.example",
    "backend/app/__init__.py",
    "backend/app/api/__init__.py",
    "backend/app/api/v1/__init__.py",
    "backend/app/core/__init__.py",
    "backend/app/db/__init__.py",
    "backend/app/models/__init__.py",
    "backend/app/schemas/__init__.py",
    "backend/app/services/__init__.py",
    "backend/app/workers/__init__.py",
    "backend/app/integrations/__init__.py",
    "backend/tests/__init__.py",
    "README.md",
    ".gitignore",
    "docker-compose.yml"
)

foreach ($file in $files) {
    $path = Join-Path $ProjectRoot $file
    if (-not (Test-Path $path)) {
        New-Item -ItemType File -Path $path | Out-Null
    }
}

$gitignorePath = Join-Path $ProjectRoot ".gitignore"
$gitignoreContent = @'
# Python
__pycache__/
*.py[cod]
.pytest_cache/
.mypy_cache/
.ruff_cache/
.venv/
venv/

# Environment variables and secrets
.env
.env.*
!.env.example

# Frontend
node_modules/
dist/
build/

# IDE / OS
.vscode/
.idea/
.DS_Store
Thumbs.db

# Logs
*.log
'@
Set-Content -Path $gitignorePath -Value $gitignoreContent -Encoding UTF8

Write-Host ""
Write-Host "ZABHRIX project structure created successfully." -ForegroundColor Green
Write-Host "Project root: $ProjectRoot"
Write-Host "Next step: create the Python virtual environment inside backend."
