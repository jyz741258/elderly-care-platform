@echo off
chcp 65001 >nul
title 智慧护理平台 - 启动中...

echo ========================================
echo     智慧护理平台 - 启动脚本
echo ========================================
echo.

cd /d E:\elderly-care-platform

echo [1/6] 检查 Docker 状态...
docker --version >nul 2>&1
if errorlevel 1 (
    echo [错误] Docker 未安装或未启动！
    echo 请先启动 Docker Desktop
    pause
    exit /b 1
)
echo Docker 运行正常！

echo.
echo [2/6] 停止旧容器...
docker-compose down 2>nul

echo.
echo [3/6] 启动 MySQL 和 Redis...
docker-compose up -d mysql redis
timeout /t 5 /nobreak >nul

echo.
echo [4/6] 启动后端服务...
docker-compose up -d backend
timeout /t 5 /nobreak >nul

echo.
echo [5/6] 启动 Nginx...
docker-compose up -d nginx

echo.
echo [6/6] 等待服务就绪...
timeout /t 10 /nobreak >nul

echo.
echo ========================================
echo     服务状态检查
echo ========================================
docker-compose ps

echo.
echo ========================================
echo     启动完成！
echo ========================================
echo.
echo 访问地址：
echo   前端首页: http://localhost
echo   后端API:  http://localhost:5000/health
echo.
echo 按任意键打开浏览器...
pause >nul

start http://localhost