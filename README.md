# 智能硬件音频功能测试平台

面向单机测试工位的 Web 平台。浏览器负责配置与查看结果，后端负责音频播放/录音、串口日志采集、用例判定与报告生成。

## 交付内容

- `backend/`：FastAPI 后端
- `frontend/`：Vue 3 前端
- `scripts/`：Docker 启停与日志脚本
- `docs/`：部署、使用、交付说明

## 功能范围

- 用户注册、登录与管理员用户管理
- 音频文件管理
- 测试用例、测试计划管理
- 按测试计划或临时用例执行测试
- 串口实时日志与导入日志两种判定模式
- 音频播放、可选录音、串口切分保存
- HTML / Excel / ZIP 报告导出
- 失败或待复核用例一键重跑

## 快速启动

### Docker 部署

```bash
cp .env.example .env
docker compose up -d --build
```

默认访问地址：

```text
http://127.0.0.1:18086
```

如需在 Linux 测试电脑内访问真实串口和声卡：

```bash
cp .env.example .env
docker compose -f docker-compose.yml -f docker-compose.hardware.yml up -d --build
```

### 本机开发启动

后端：

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python run.py
```

前端：

```bash
cd frontend
npm install
npm run dev
```

本机运行时，数据默认写入项目根目录 `runtime/`，与 Docker 部署保持一致。

Docker 部署默认只暴露前端端口 `18086`，后端容器仅在 Compose 内部网络中被前端反向代理访问，不对宿主机暴露。

## 文档索引

- [部署说明](docs/DEPLOYMENT.md)
- [使用说明](docs/USAGE.md)
- [交付与验收说明](docs/HANDOVER.md)

## 默认目录

```text
runtime/
├── data/      # SQLite 数据库、测试任务数据
└── storage/   # 音频、日志、录音、报告
```

运行后目录会自动创建。交付基线不保留示例数据库、录音、日志和报告产物；如果本机曾跑过 Docker，请在打包前额外清理已有 `runtime/` 数据。

## 当前不包含

- APx500、LabVIEW、ADB、JLink 集成
- 自动距离/角度控制
- 公网多机部署方案

## 验证

建议至少执行：

```bash
cd backend
python -m compileall app

cd ../frontend
npm run build
```
