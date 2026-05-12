# QA Prompt: API 后端验收

## 你的角色
你是 QA 工程师。验证 `server/` 目录下的 FastAPI 后端服务。

启动方式：
`uvicorn server.main:app --reload --port 8000`

## 一、启动检查
- [ ] 启动无报错
- [ ] `http://localhost:8000/docs` 显示 Swagger UI，列出 9 个接口

## 二、接口测试（用 curl 或 Postman）

### Test 1: `POST /api/v1/diagnose`（正常文本）
输入含 `thermalmonitord`、`PRS0` 的日志文本。
- [ ] 200，返回 `diagnosis_id`、`category`、`confidence.score`

### Test 2: `POST /api/v1/diagnose`（空输入）
- [ ] 不崩溃，返回 400 或低置信度结果

### Test 3: `POST /api/v1/diagnose`（JetsamEvent）
- [ ] `log_type = "JetsamEvent"`，不判为硬件 panic

### Test 4: `POST /api/v1/diagnose/image`
- [ ] 英文 OCR 正常返回，包含 `ocr_text`
- [ ] 超大文件返回错误

### Test 5: `POST /api/v1/diagnose/file`
- [ ] `.ips` / `.txt` 正常识别
- [ ] 非法文件类型返回错误

### Test 6: `POST /api/v1/diagnose/{id}/questionnaire`
- [ ] 更新诊断结果，置信度可能变化
- [ ] 不存在的 id 返回 404

### Test 7: `GET /api/v1/report/{id}` 和 `/full` 和 `/tech`
- [ ] 免费报告正常返回
- [ ] `/full` 未付费时返回 402/403
- [ ] 不存在的 id 返回 404

### Test 8: `POST /api/v1/report/{id}/feedback`
- [ ] 反馈写入数据库

### Test 9: `GET /api/v1/history`
- [ ] 返回历史记录，支持分页

## 三、数据库检查
- [ ] 诊断记录数与测试调用次数一致
- [ ] feedback 正确关联 `diagnosis_id`

## 四、错误处理
- [ ] 缺必填字段 -> 422
- [ ] id 不存在 -> 404
- [ ] 统一错误格式 `{"error": {"code": "...", "message": "..."}}`
- [ ] 不暴露内部堆栈

## 五、Code Review
- [ ] CORS 允许 `localhost:5173`
- [ ] 数据库连接正确释放
- [ ] OCR 仅走 PaddleOCR，英文日志配置正确
- [ ] 密钥通过环境变量，不硬编码

## 输出
输出验收报告（PASS/FAIL + 问题列表）
