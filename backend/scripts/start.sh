#!/bin/bash

# 智慧护理平台启动脚本

set -e

echo "=========================================="
echo "   智慧护理平台 - 启动脚本"
echo "=========================================="

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

# 检查Docker是否安装
if ! command -v docker &> /dev/null; then
    echo -e "${RED}错误: Docker未安装${NC}"
    exit 1
fi

if ! command -v docker-compose &> /dev/null; then
    echo -e "${RED}错误: Docker Compose未安装${NC}"
    exit 1
fi

# 创建必要的目录
echo -e "${YELLOW}创建数据目录...${NC}"
mkdir -p data/{mysql,redis,spark}
mkdir -p logs/{nginx,app}

# 设置权限
chmod -R 755 data logs

# 停止旧容器
echo -e "${YELLOW}停止旧容器...${NC}"
docker-compose down 2>/dev/null || true

# 拉取镜像
echo -e "${YELLOW}拉取依赖镜像...${NC}"
docker pull mysql:8.0
docker pull redis:7-alpine
docker pull nginx:alpine
docker pull bitnami/spark:3.5

# 构建后端镜像
echo -e "${YELLOW}构建后端镜像...${NC}"
docker build -f Dockerfile.backend -t elderly-care-backend:latest .

# 启动服务
echo -e "${YELLOW}启动服务...${NC}"
docker-compose up -d

# 等待服务启动
echo -e "${YELLOW}等待服务启动...${NC}"
sleep 10

# 检查服务状态
echo -e "${YELLOW}检查服务状态...${NC}"
docker-compose ps

# 初始化数据库
echo -e "${YELLOW}初始化数据库...${NC}"
docker exec elderly_care_backend python -c "
from app import create_app, db
from app.models.mysql.user import User
from app.models.mysql.service import ServiceCategory, Service

app = create_app()
with app.app_context():
    db.create_all()
    print('数据库表创建成功')
"

echo -e "${GREEN}=========================================="
echo "   启动完成！"
echo "   访问地址: http://localhost"
echo "==========================================${NC}"