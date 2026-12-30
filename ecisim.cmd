@echo off
rem Senaryo planlama ve model duzenleme ekranini acar.
python "%~dp0studio\sunucu.py" %*
if errorlevel 1 pause
