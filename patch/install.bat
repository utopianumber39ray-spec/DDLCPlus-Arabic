@echo off
title DDLC+ Arabic v1.5.0 to v1.5.1 Patch
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1" %*
exit /b %errorlevel%
