@echo off
rem Lance l'interface de Subtil dans le navigateur. Laisser cette fenêtre ouverte pendant l'utilisation.
rem Avec des arguments, lance la commande correspondante (Subtil.cmd doctor : diagnostic complet).
cd /d "%~dp0"
set PATH=C:\subtil\outils\uv;C:\subtil\outils\ffmpeg\bin;%PATH%
set UV_PROJECT_ENVIRONMENT=C:\subtil\venv
set UV_PYTHON_INSTALL_DIR=C:\subtil\python
set UV_PYTHON_PREFERENCE=only-managed
if not defined UV_CACHE_DIR set UV_CACHE_DIR=C:\subtil\cache-uv
if "%~1"=="" (uv run --no-dev --extra gpu subtil ui) else (uv run --no-dev --extra gpu subtil %*)
pause
