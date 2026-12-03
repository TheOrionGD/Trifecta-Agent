$ErrorActionPreference = "Continue"

$ColorSuccess = "Green"
$ColorWarning = "Yellow"
$ColorError = "Red"
$ColorInfo = "Cyan"
$venv = Join-Path $PWD ".venv\Scripts"

function Write-StyledHeader {
    param([string]$Title)
    Write-Host "=====================================================================" -ForegroundColor $ColorInfo
    Write-Host "  $Title" -ForegroundColor $ColorInfo
    Write-Host "=====================================================================" -ForegroundColor $ColorInfo
    Write-Host ""
}

function Kill-Port {
    param([int]$Port)
    $connections = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
    if ($connections) {
        foreach ($conn in $connections) {
            $pidToKill = $conn.OwningProcess
            if ($pidToKill -and $pidToKill -ne 0) {
                Write-Host "  [i] Found process $pidToKill on port $Port" -ForegroundColor $ColorWarning
                Stop-Process -Id $pidToKill -Force -ErrorAction SilentlyContinue
                Write-Host "  [OK] Killed process PID $pidToKill on port $Port" -ForegroundColor $ColorSuccess
            }
        }
    } else {
        Write-Host "  [i] No process found listening on port $Port." -ForegroundColor Gray
    }
}

while ($true) {
    Clear-Host
    Write-StyledHeader "TRIFSTUDX AGENT - DEVELOPMENT CONTROL PANEL"
    Write-Host "Please select an option:" -ForegroundColor Gray
    Write-Host "  [1] Run All Services (Frontend, Backend, & ADK Playground) in separate windows" -ForegroundColor $ColorSuccess
    Write-Host "  [2] Run dev servers concurrently in one shell (using npx concurrently)" -ForegroundColor $ColorSuccess
    Write-Host "  [3] Install All Dependencies (Python virtual environment & Frontend npm)" -ForegroundColor $ColorWarning
    Write-Host "  [4] Run Frontend only (port 7860)" -ForegroundColor White
    Write-Host "  [5] Run Backend Dashboard only (port 8080)" -ForegroundColor White
    Write-Host "  [6] Run ADK Playground only (port 8001)" -ForegroundColor White
    Write-Host "  [7] Terminate All Services (kill ports 7860, 8080, 8001)" -ForegroundColor $ColorError
    Write-Host "  [8] Run Local Evaluations (Generate Traces & Grade)" -ForegroundColor $ColorWarning
    Write-Host "  [9] Exit" -ForegroundColor White
    Write-Host ""

    $choice = Read-Host "Select option (1-9)"
    Write-Host ""

    switch ($choice) {
        "1" {
            Write-Host "Starting all services in separate windows..." -ForegroundColor $ColorInfo
            Start-Process powershell -ArgumentList "-NoExit -Command `"cd '$PWD\frontend'; npm.cmd run dev`""
            Start-Process powershell -ArgumentList "-NoExit -Command `"cd '$PWD'; & '$venv\python.exe' -m uvicorn trifstudx_agent.dashboard:app --port 8080 --reload`""
            Start-Process powershell -ArgumentList "-NoExit -Command `"cd '$PWD'; & '$venv\python.exe' -m uvicorn trifstudx_agent.fast_api_app:app --port 8001`""
        }
        "2" {
            Write-Host "Starting dev servers concurrently..." -ForegroundColor $ColorInfo
            $concurrentArgs = 'concurrently "npm.cmd run dev --prefix frontend" "{0}\python.exe -m uvicorn trifstudx_agent.dashboard:app --port 8080 --reload"' -f $venv
            Start-Process cmd.exe -ArgumentList "/c npx.cmd $concurrentArgs" -NoNewWindow -Wait
        }
        "3" {
            Write-Host "Installing all dependencies..." -ForegroundColor $ColorInfo
            Write-Host "  [i] Syncing Python dependencies with uv..." -ForegroundColor Gray
            uv sync --all-extras
            Write-Host "  [i] Installing frontend npm packages..." -ForegroundColor Gray
            Push-Location "$PWD\frontend"
            npm.cmd install
            Pop-Location
        }
        "4" {
            Write-Host "Starting Frontend only..." -ForegroundColor $ColorInfo
            Start-Process powershell -ArgumentList "-NoExit -Command `"cd '$PWD\frontend'; npm.cmd run dev`""
        }
        "5" {
            Write-Host "Starting Backend Dashboard only..." -ForegroundColor $ColorInfo
            Start-Process powershell -ArgumentList "-NoExit -Command `"cd '$PWD'; & '$venv\python.exe' -m uvicorn trifstudx_agent.dashboard:app --port 8080 --reload`""
        }
        "6" {
            Write-Host "Starting ADK Playground only..." -ForegroundColor $ColorInfo
            Start-Process powershell -ArgumentList "-NoExit -Command `"cd '$PWD'; & '$venv\python.exe' -m uvicorn trifstudx_agent.fast_api_app:app --port 8001`""
        }
        "7" {
            Write-Host "TERMINATING ALL SERVICES..." -ForegroundColor $ColorWarning
            Kill-Port 7860
            Kill-Port 8080
            Kill-Port 8001
        }
        "8" {
            Write-Host "Running Local Evaluations..." -ForegroundColor $ColorInfo
            Start-Process "$venv\python.exe" -ArgumentList "tests/eval/generate_traces.py" -NoNewWindow -Wait
            Start-Process "$venv\python.exe" -ArgumentList "-m google.agents.cli.main eval grade --config tests/eval/eval_config.yaml" -NoNewWindow -Wait
        }
        "9" {
            Write-Host "Goodbye!" -ForegroundColor $ColorSuccess
            exit
        }
        default {
            Write-Host "Invalid option. Please try again." -ForegroundColor $ColorError
        }
    }
    
    if ($choice -ne "9") {
        Write-Host ""
        Write-Host "Press any key to return to menu..." -ForegroundColor Gray
        $null = $Host.UI.RawUI.ReadKey('NoEcho,IncludeKeyDown')
    }
}
