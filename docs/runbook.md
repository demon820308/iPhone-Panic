# 运行与验收说明

更新时间：2026-05-11

这份文档面向需要本地运行、复验、联调或做交接演示的人。

## 1. 环境准备

建议环境：

- Python 3.12+
- Node.js 18+
- PowerShell

当前仓库没有锁定型依赖文件，后端依赖需要手动安装。

### 后端依赖

```powershell
python -m pip install fastapi uvicorn pydantic python-multipart pillow numpy pytest httpx paddleocr paddlepaddle
```

### 前端依赖

```powershell
cd "E:\iPhone Panic\frontend"
npm install
```

## 2. 推荐启动顺序

### 启动后端

在仓库根目录执行：

```powershell
python -m uvicorn server.main:app --reload --port 8000
```

后端健康检查：

- [http://127.0.0.1:8000/healthz](http://127.0.0.1:8000/healthz)
- [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- [http://127.0.0.1:8000/openapi.json](http://127.0.0.1:8000/openapi.json)

### 启动前端

```powershell
cd "E:\iPhone Panic\frontend"
npm run dev
```

前端默认地址：

- [http://127.0.0.1:5173](http://127.0.0.1:5173)

### 构建前端

```powershell
cd "E:\iPhone Panic\frontend"
npm run build
```

## 3. 本地体验的最短路径

建议用下面顺序做一次完整体验：

1. 打开首页
2. 进入上传页
3. 任选一种方式发起首轮诊断：
   - `Paste Text`
   - `File Upload`
   - `Image Upload`
4. 查看确认页和初筛结果
5. 提交问诊补充
6. 查看完整报告和技师报告
7. 登录后查看历史记录
8. 需要的话进入 `/admin` 检查后台

## 4. 登录与管理员

### 短信验证码登录

当前验证码是本地 mock，不接第三方短信。

使用方式：

1. 输入手机号
2. 点击“获取验证码”
3. 去后端控制台查看打印的验证码
4. 输入验证码完成登录

### 创建管理员账号

```powershell
python -m server.seed_admin 13800008000
```

脚本会自动创建或提升该手机号为 `admin`。

## 5. OCR 与 LLM

### OCR

当前图片诊断使用真实 `PaddleOCR`。

相关特点：

- 默认 OCR 语言：`en`
- 首次运行会初始化模型，速度会比后续请求慢
- 如果本机没有 `paddleocr` / `paddlepaddle`，图片诊断会明确报错

### LLM

LLM 默认是否启用，取决于数据库设置或环境变量。

常用变量：

- `IPANIC_LLM_ENABLED`
- `IPANIC_LLM_PROVIDER`
- `IPANIC_LLM_MODEL`
- `IPANIC_LLM_BASE_URL`
- `IPANIC_LLM_API_KEY`
- `IPANIC_LLM_TIMEOUT_SECONDS`

当前默认超时为 `90` 秒。

补充说明：

- 首轮 `Start Diagnosis` 已按产品规则改为不让 AI 参与
- 问诊后、完整报告、技师报告链路仍可使用 AI

## 6. 常用测试命令

### 全量测试

```powershell
pytest tests/ -v --tb=short
```

### 数据校验

```powershell
python tests/qa_data_validation.py
```

### API 回归

```powershell
pytest -q tests/test_api_backend.py
```

### AI 集成回归

```powershell
pytest -q tests/test_llm_service.py tests/test_engine_ai_integration.py
```

### 会员与权限

```powershell
pytest -q tests/test_auth.py tests/test_usage.py
```

### 管理后台

```powershell
pytest -q tests/test_admin_routes.py
```

## 7. 常见问题

### 端口占用

如果 `8000` 端口已被占用：

- 停掉旧进程，或
- 改用其他端口重新启动

### 前端 CORS 报错

推荐前后端都统一使用本地地址：

- 前端：`http://127.0.0.1:5173`
- 后端：`http://127.0.0.1:8000`

### OCR 慢

常见原因：

- 首次模型初始化
- CPU 推理
- 截图过大

### 报告里没有完整 AI 内容

常见原因：

- LLM 未启用
- API key 无效
- LLM 调用超时

## 8. 验收对照材料

如需按历史 QA 口径复验，请参考：

- [总 QA 汇总](E:\iPhone Panic\reports\qa_overall_summary.md)
- [最终交付清单](E:\iPhone Panic\reports\final_delivery_checklist.md)
