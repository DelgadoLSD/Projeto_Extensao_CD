@echo off
rem Abre a interface do CRIS no navegador. Basta dar dois cliques.
title CRIS
cd /d "%~dp0"

rem Se o site ja estiver aberto, so abre o navegador.
curl.exe -s -m 3 http://localhost:8000/ 2>nul | findstr /c:"CRIS" >nul
if not errorlevel 1 (
  start "" http://localhost:8000
  exit /b 0
)

rem Usa o Python do projeto (.venv) ou, sem ele, o instalado no computador.
set "PYTHON="
if exist ".venv\Scripts\python.exe" ".venv\Scripts\python.exe" --version >nul 2>&1 && set PYTHON=".venv\Scripts\python.exe"
if not defined PYTHON py -3 --version >nul 2>&1 && set "PYTHON=py -3"
if not defined PYTHON python --version >nul 2>&1 && set "PYTHON=python"
if not defined PYTHON (
  echo O Python nao foi encontrado neste computador.
  echo Instale em https://www.python.org/downloads/ e abra este arquivo de novo.
  echo.
  pause
  exit /b 1
)

echo O site do CRIS vai abrir no navegador.
echo Deixe esta janela aberta enquanto usar o site. Para desligar, feche a janela.
echo.
%PYTHON% -m _gp3_interface_e_avaliacao.interface %*
if errorlevel 1 (
  echo.
  echo O site nao abriu. A mensagem acima diz o motivo.
  pause
)
