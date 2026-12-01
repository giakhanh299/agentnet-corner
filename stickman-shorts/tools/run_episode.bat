@echo off
setlocal
cd /d "%~dp0..\.."
if "%~1"=="" (
  echo Usage: tools\run_episode.bat "path\to\script.yaml" "E:\output-folder"
  exit /b 2
)
if "%~2"=="" (
  echo Supply a separate output folder. Existing episode assets are not overwritten.
  exit /b 2
)
python -m auto99.studio_cli run-local --spec "%~1" --out "%~2" --quality high
exit /b %errorlevel%
