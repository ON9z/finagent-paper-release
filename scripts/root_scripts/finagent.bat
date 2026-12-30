@echo off
REM FinAgent Launcher - uses the correct Python 3.11 installation
set PYTHON=C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe
"%PYTHON%" -m src.main %*
