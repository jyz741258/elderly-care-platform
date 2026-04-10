@echo off
chcp 65001 >nul
title 智慧护理平台 - 局域网访问地址

echo ========================================
echo   智慧护理平台 - 局域网访问地址
echo ========================================
echo.

set "LAN_IP="

for /f "tokens=2 delims=:" %%i in ('ipconfig ^| findstr /R /C:"IPv4 地址" /C:"IPv4 Address"') do (
    set "candidate=%%i"
    set "candidate=!candidate: =!"
)

setlocal enabledelayedexpansion
for /f "tokens=2 delims=:" %%i in ('ipconfig ^| findstr /R /C:"IPv4 地址" /C:"IPv4 Address"') do (
    set "line=%%i"
    set "line=!line: =!"
    if not "!line!"=="" (
        if /I not "!line:~0,4!"=="172." (
            if /I not "!line:~0,8!"=="192.168." (
                rem keep scanning
            )
        )
    )
)

for /f "tokens=2 delims=:" %%i in ('ipconfig ^| findstr /R /C:"IPv4 地址.*192.168\." /C:"IPv4 Address.*192.168\."') do (
    set "LAN_IP=%%i"
    set "LAN_IP=!LAN_IP: =!"
)

if "!LAN_IP!"=="" (
    for /f "tokens=2 delims=:" %%i in ('ipconfig ^| findstr /R /C:"IPv4 地址" /C:"IPv4 Address"') do (
        set "LAN_IP=%%i"
        set "LAN_IP=!LAN_IP: =!"
        goto :ip_found
    )
)

:ip_found
if "!LAN_IP!"=="" (
    echo [错误] 未找到可用 IPv4 地址
    echo 请检查网络连接后重试
    pause
    exit /b 1
)

echo 当前可访问地址：
echo   http://!LAN_IP!
echo.
echo 本机也可访问：
echo   http://localhost
echo.
echo 正在打开浏览器...
start http://!LAN_IP!

endlocal

