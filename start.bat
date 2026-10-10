@echo off
setlocal enabledelayedexpansion
title Personal Notes - Launcher

set "ROOT=%~dp0"
if "%ROOT:~-1%"=="\" set "ROOT=%ROOT:~0,-1%"

set "HOST=127.0.0.1"
set "PORT=5000"
set "URL=http://%HOST%:%PORT%/"

echo ============================================================
echo   Personal Notes - one click start
echo   Root : %ROOT%
echo   URL  : %URL%
echo ============================================================
echo.

rem ---------- step 1: locate Python ----------
set "PY="
where python >nul 2>nul
if not errorlevel 1 set "PY=python"
if defined PY goto :have_python
where py >nul 2>nul
if not errorlevel 1 set "PY=py"
if defined PY goto :have_python
goto :no_python

:have_python
echo [1/5] Python       : %PY%
"%PY%" --version

rem ---------- step 2: check dependencies ----------
"%PY%" -c "import flask, markdown, bleach" >nul 2>nul
if errorlevel 1 goto :no_deps
echo [2/5] Dependencies : OK

rem ---------- step 3: is the service already up ----------
call :check_health
if "!HEALTH!"=="1" goto :already_running
echo [3/5] Health check : not running yet

rem ---------- step 4: is the port taken by another process ----------
call :find_port_pid
if defined PORT_PID goto :port_busy
echo [4/5] Port %PORT%    : free

rem ---------- step 5: launch and wait for ready ----------
echo [5/5] Starting the service in a new window ...
ver >nul
start "Personal Notes - Flask" /D "%ROOT%" "%ComSpec%" /k "%PY% app.py"
if errorlevel 1 goto :fail_start

set /a TRIES=0
:wait_loop
set /a TRIES+=1
call :check_health
if "!HEALTH!"=="1" goto :ready
if !TRIES! GEQ 60 goto :timeout
timeout /t 2 /nobreak >nul
goto :wait_loop

:ready
echo.
echo Service is ready at %URL%
echo Opening the browser ...
start "" "%URL%"
echo.
echo The server keeps running in its own window.
echo To stop it, close that window or stop the python process.
pause
exit /b 0

:already_running
echo.
echo Service is already running at %URL%
echo Opening the browser ...
start "" "%URL%"
pause
exit /b 0

rem ---------- failure paths ----------
:no_python
set "FAIL_MSG=Python was not found in PATH. Install Python 3 and retry."
goto :fail

:no_deps
set "FAIL_MSG=Python packages are missing. Run: pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple"
goto :fail

:fail_start
set "FAIL_MSG=Could not launch the service process."
goto :fail

:timeout
set "FAIL_MSG=Service did not become ready within 120 seconds. Check the service window for errors."
goto :fail

:port_busy
set "FAIL_MSG=Port %PORT% is already in use by PID !PORT_PID! but nothing answers at %URL%. If it is a leftover python process, stop it with: taskkill /PID !PORT_PID! /F"
goto :fail

:fail
echo.
echo FAILED: !FAIL_MSG!
echo.
pause
exit /b 1

rem ---------- helpers ----------
:check_health
set "HEALTH=0"
curl.exe -fsS -o nul --max-time 5 "%URL%" >nul 2>nul
if not errorlevel 1 set "HEALTH=1"
exit /b 0

:find_port_pid
set "PORT_PID="
for /f "tokens=5" %%p in ('netstat -ano ^| findstr /C:":%PORT% " ^| findstr /C:"LISTENING"') do set "PORT_PID=%%p"
exit /b 0
