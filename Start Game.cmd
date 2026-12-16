@echo off
cd /d "%~dp0"
if exist "C:\Users\jaga1\Music\AI Proofing\VLM\LAMAR\python_embed\python.exe" (
  "C:\Users\jaga1\Music\AI Proofing\VLM\LAMAR\python_embed\python.exe" run_local.py --server.port=8501 --browser.gatherUsageStats=false
) else (
  python run_local.py --server.port=8501 --browser.gatherUsageStats=false
)
pause
