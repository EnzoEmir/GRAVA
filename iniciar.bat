@echo off
rem Inicia o GRAVA no Windows: cria o ambiente virtual e instala as dependencias na primeira vez.
rem Opcoes sao repassadas ao app, ex.: iniciar.bat --porta 8080 --sem-navegador
setlocal
cd /d "%~dp0"

set "PYTHON_VENV=.venv\Scripts\python.exe"
set "MARCADOR_DEPENDENCIAS=.venv\requisitos-instalados.txt"

if exist "%PYTHON_VENV%" goto :verificar_versao
call :encontrar_python
if errorlevel 1 goto :erro_python
echo Criando o ambiente virtual em .venv...
%PYTHON_BASE% -m venv .venv
if errorlevel 1 goto :erro_venv

:verificar_versao
"%PYTHON_VENV%" -c "import sys; sys.exit(sys.version_info < (3, 11))"
if errorlevel 1 goto :erro_versao_venv
"%PYTHON_VENV%" -m pip --version >nul 2>&1
if errorlevel 1 goto :erro_venv_incompleto

rem Reinstala so quando o requirements.txt mudou desde a ultima instalacao.
fc /b requirements.txt "%MARCADOR_DEPENDENCIAS%" >nul 2>&1
if not errorlevel 1 goto :iniciar
echo Instalando as dependencias - so na primeira vez ou quando o requirements.txt mudar...
"%PYTHON_VENV%" -m pip install --upgrade pip >nul
"%PYTHON_VENV%" -m pip install -r requirements.txt
if errorlevel 1 goto :erro_instalacao
copy /y requirements.txt "%MARCADOR_DEPENDENCIAS%" >nul

:iniciar
"%PYTHON_VENV%" -m app %*
exit /b %errorlevel%

:encontrar_python
py -3 -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>&1
if errorlevel 1 goto :tentar_python
set "PYTHON_BASE=py -3"
exit /b 0
:tentar_python
python -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>&1
if errorlevel 1 exit /b 1
set "PYTHON_BASE=python"
exit /b 0

:erro_python
echo Python 3.11 ou mais novo nao encontrado. Instale em https://www.python.org/downloads/ e marque "Add python.exe to PATH".
pause
exit /b 1

:erro_venv
if exist .venv rmdir /s /q .venv
echo Nao foi possivel criar o ambiente virtual em .venv.
pause
exit /b 1

:erro_venv_incompleto
echo O ambiente .venv esta incompleto, sem pip. Apague a pasta .venv e rode este script de novo.
pause
exit /b 1

:erro_versao_venv
echo O ambiente .venv usa um Python anterior ao 3.11. Apague a pasta .venv e rode este script de novo.
pause
exit /b 1

:erro_instalacao
echo A instalacao das dependencias falhou. Verifique sua conexao com a internet e tente de novo.
pause
exit /b 1
