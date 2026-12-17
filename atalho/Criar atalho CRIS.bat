@echo off
rem Cria na area de trabalho o atalho do CRIS, com a logo. Basta dar dois cliques, uma vez em cada computador.
title CRIS
for %%p in ("%~dp0..") do set "PROJETO=%%~fp"
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference = 'Stop'; $a = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'CRIS.lnk')); $a.TargetPath = Join-Path $env:PROJETO 'Abrir CRIS.bat'; $a.WorkingDirectory = $env:PROJETO; $a.IconLocation = (Join-Path $env:PROJETO 'atalho\cris.ico') + ',0'; $a.Description = 'Abrir o site do CRIS'; $a.Save()"
if errorlevel 1 (
  echo.
  echo O atalho nao foi criado. A mensagem acima diz o motivo.
) else (
  echo Pronto: o atalho CRIS esta na area de trabalho.
  echo Se a pasta do projeto mudar de lugar, abra este arquivo de novo.
)
echo.
pause
