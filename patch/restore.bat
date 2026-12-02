@echo off
title Restore DDLC+ Arabic v1.5.0
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0restore.ps1" %*
exit /b %errorlevel%
