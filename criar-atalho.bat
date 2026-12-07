@echo off
rem Cria o atalho "GRAVA" na area de trabalho, com o icone do projeto, apontando para o iniciar.bat.
rem Se a pasta do projeto mudar de lugar, rode de novo: o atalho e substituido.
setlocal
cd /d "%~dp0"

powershell -NoProfile -Command "$ErrorActionPreference = 'Stop'; $pastaProjeto = (Get-Location).Path; $caminhoAtalho = Join-Path ([Environment]::GetFolderPath('Desktop')) 'GRAVA.lnk'; $atalho = (New-Object -ComObject WScript.Shell).CreateShortcut($caminhoAtalho); $atalho.TargetPath = Join-Path $pastaProjeto 'iniciar.bat'; $atalho.WorkingDirectory = $pastaProjeto; $atalho.IconLocation = Join-Path $pastaProjeto 'app\estatico\imagens\grava.ico'; $atalho.Description = 'Gera Resumos, Avalia e Verifica o Aprendizado'; $atalho.Save(); Write-Host ('Atalho criado: ' + $caminhoAtalho)"
if errorlevel 1 goto :erro
echo Abra o GRAVA pelo icone na area de trabalho.
pause
exit /b 0

:erro
echo Nao foi possivel criar o atalho.
pause
exit /b 1
