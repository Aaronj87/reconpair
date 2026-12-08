# One command setup and run for the web UI (Windows PowerShell mirror of run.sh).
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (-not (Test-Path ".venv")) {
    try { py -m venv .venv } catch { python -m venv .venv }
    & .venv\Scripts\pip.exe install -r requirements.txt
}
& .venv\Scripts\python.exe app.py
