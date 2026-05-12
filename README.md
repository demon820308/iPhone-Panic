# iPhone Panic

<div align=""center">
  <img src="https://img.shields.io/badge/Python-3.12+-blue.svg" alt="Python">
  <img src="https://img.shields.io/badge/FastAPI-0.100+-green.svg" alt="FastAPI">
  <img src="https://img.shields.io/badge/React-18-61dafb.svg" alt="React">
  <img src="https://img.shields.io/badge/License-MIT-yellow.svg" alt="License">
</div>

> 一个面向 iPhone Panic Log 的智能诊断工具，帮助你快速判断问题类型、定位原因并给出修复建议。

## ✨ 功能特性

| 模块 | 描述 |
|------|------|
| 🖥️ **规则引擎** (`engine/`) | 基于海量案例的规则匹配与报产生成 |
| ⚡ **FastAPI 后端** (`server/`) | 高性能 RESTful API 服务 |
| 🎨 **React 前端** (`frontend/`) | 现代化的 Web 诊断界面 |
| 📋 **规则数据** (`data/`) | 覆盖多代 iPhone 机型 (7~16 Plus) |
| 🔧 **自动化测试** (`tests/`) | 全链路集成测试保障稳定性 |
| 📊 **报告中心** (`reports/`) | QA 交付物与交流文档 |

## 🚀 快速开始

### 环境要求

- **Python** 3.12+
- **Node.js** 18+
- **PowerShell** 5.1+

### 安装依赖

**后端依赖：**

```bash
pip install fastapi uvicorn pydantic python-multipart pillow numpy pytest httpx paddleocr paddlepaddle
```

**前端依赖：**

```bash
cd frontend
npm install
```

### 启动服务

**1. 启动后端**

```bash
cd server
uvicorn main:app --reload --port 8000
```

启动后可访问：
- 健康检查: http://127.0.0.1:8000/healthz
- API 文档: http://127.0.0.1:8000/docs

**2. 启动前端**

```bash
cd frontend
npm run dev
```

访问地址: http://127.0.0.1:5173

## 📁 项目结构

```
iPhone-Panic/
├── engine/              # 规则引擎与诊断核心
├── server/              # FastAPI 后端服务
├── frontend/            # React 前端应用
├── data/                # 规则与案例数据
│   ├── rules_v2.json    # 诊断规则库
│   └── cases/           # 真实 Panic 案例
├── tests/               # 自动化测试套件
├── reports/             # QA 交付文档
├── docs/                # 项目文档
└── prompts/             # AI 提示词模板
```

## 🧪 测试

**运行全部测试：**
```bash
pytest tests/ -v
```

**运行特定模块测试：**
```bash
pytest tests/test_api_backend.py -v
pytest tests/test_engine_e2e.py -v
```

## 📚 文档

- [项目结项文档](docs/project_closeout.md)
- [运维手册](docs/runbook.md)
- [模块结构说明](docs/module_guide.md)
- [已知限制与维护建议](docs/known_limits_and_maintenance.md)
- [交付索引](reports/delivery_index.md)

## 🔧 技术栈

<div align=""center">
  <img src="https://skillicons.dev/icons?i=python,fastapi,react,vite,sqlite,git" />
</div>

- **后端**: Python 3.12 + FastAPI + Pydantic + PaddleOCR
- **前端**: React 18 + Vite + TypeScript
- **数据库**: SQLite (开发) / PostgreSQL (生产)
- **AI 集成**: OpenAI GPT-4 / 本地模型

## 📝 许可证

本项目仅供学习交流使用。
