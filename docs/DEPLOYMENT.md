# 部署说明

## 1. 运行方式

平台支持两种方式：

- Docker Compose：适合交付和测试工位部署
- 本机 Python + Node.js：适合开发调试

## 2. Docker Compose 部署

### 2.1 普通模式

```bash
cp .env.example .env
docker compose up -d --build
```

访问地址：

```text
http://127.0.0.1:18086
```

### 2.2 Linux 硬件访问模式

用于容器内直接访问宿主机串口和声卡：

```bash
cp .env.example .env
docker compose -f docker-compose.yml -f docker-compose.hardware.yml up -d --build
```

或：

```bash
USE_HARDWARE=1 ./scripts/start-docker.sh
```

说明：

- 该模式会给后端容器开启 `privileged`
- 会映射宿主机 `/dev`
- 仅建议在内网测试工位使用

### 2.3 常用命令

启动：

```bash
./scripts/start-docker.sh
```

停止：

```bash
./scripts/stop-docker.sh
```

查看日志：

```bash
./scripts/logs-docker.sh
```

## 3. 环境变量

配置文件为根目录 `.env`，建议至少关注：

- `FRONTEND_PORT`：前端访问端口，默认 `18086`
- `SECRET_KEY`：登录 token 签名密钥，交付前应修改
- `TOKEN_EXPIRE_HOURS`：登录有效期
- `CORS_ORIGINS`：允许访问的来源

当前 Docker 部署只暴露一个宿主机端口：

- `18086 -> frontend:80`

后端 `8000` 仅在 Docker Compose 内部网络使用，不对外暴露。

镜像拉取较慢时，可切换基础镜像：

```env
PYTHON_BASE_IMAGE=docker.m.daocloud.io/library/python:3.12-slim
NODE_BASE_IMAGE=node:22-alpine
NGINX_BASE_IMAGE=nginx:1.27-alpine
```

## 4. 本机开发运行

### 4.1 后端

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python run.py
```

后端地址：

```text
http://127.0.0.1:8000
http://127.0.0.1:8000/docs
```

### 4.2 前端

```bash
cd frontend
npm install
npm run dev
```

前端地址：

```text
http://127.0.0.1:5173
```

## 5. 数据目录

平台统一使用项目根目录 `runtime/`：

```text
runtime/
├── data/
└── storage/
```

其中：

- `runtime/data/`：SQLite 数据库、测试任务目录
- `runtime/storage/audio/`：上传的音频
- `runtime/storage/logs/`：串口与调试日志
- `runtime/storage/reports/`：导出报告及压缩包

## 6. 交付建议

- 删除旧的 `runtime/` 运行数据后再打包
- 修改 `.env` 中 `SECRET_KEY`
- 在目标测试电脑上验证串口、声卡和浏览器访问
- 如使用 Linux 硬件模式，确认容器内能看到目标 `/dev/ttyUSB*` 或 `/dev/ttyACM*`
