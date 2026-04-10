@echo off
chcp 65001 >nul
title 智慧护理平台 - 停止中...

echo ========================================
echo     正在停止智慧护理平台...
echo ========================================

cd /d E:\elderly-care-platform

docker-compose down

echo.
echo 所有服务已停止！
pause