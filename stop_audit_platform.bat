@echo off
REM SPDX-License-Identifier: BUSL-1.1
REM Copyright (c) 2027 Malwin T'ng Ming Wei
chcp 65001 >nul
title Stop Audit Platform
python "%~dp0audit_platform.py" stop
if errorlevel 1 pause
ping -n 3 127.0.0.1 >nul
