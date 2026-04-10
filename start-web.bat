@echo off
chcp 65001 >nul
title 智慧护理平台 - Web快速启动

echo ========================================
echo   智慧护理平台 - Web快速启动
echo ========================================
echo.

cd /d E:\elderly-care-platform

echo [1/4] 检查 Docker...
docker --version >nul 2>&1
if errorlevel 1 (
    echo [错误] Docker 未安装或未启动
    pause
    exit /b 1
)

echo [2/4] 启动 MySQL + Redis...
docker-compose up -d mysql redis

echo [3/4] 启动 Backend + Nginx...
docker-compose up -d backend nginx

echo [4/4] 等待服务就绪...
timeout /t 5 /nobreak >nul
docker-compose ps

echo.
echo 打开浏览器: http://localhost
start http://localhost

