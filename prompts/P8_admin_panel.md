# Prompt: 管理后台

## 你的角色
你是全栈工程师。你的任务是为 iPhone Panic 诊断系统构建管理后台，供管理员管理会员、配置 LLM、查看运营数据。

## 前置依赖
- `server/` 已有 FastAPI + SQLite（含 users、diagnoses、feedbacks、settings 表）
- `frontend/` 已有 Vite + React Web App
- 已有认证中间件（`require_admin`）

## 管理后台页面（路由 `/admin/*`）

### 访问控制
- 仅 `role = "admin"` 的用户可访问
- 非 admin 访问 `/admin` 时重定向到首页

---

### Page 1: Dashboard 数据总览 (`/admin`)

| 卡片 | 数据 |
|------|------|
| 今日诊断数 | 当日 diagnoses 表 COUNT |
| 总诊断数 | 全部 COUNT |
| 注册用户数 | users 表 COUNT |
| VIP 会员数 | role="vip" 且未过期的 COUNT |
| 今日 AI 调用数 | 当日 AI 调用次数 |

| 图表 | 说明 |
|------|------|
| 7 日诊断趋势 | 折线图 |
| 故障分类分布 | 饼图（按 category 分组） |
| Top 10 命中规则 | 柱状图 |
| 付费转化率 | 免费→VIP 漏斗 |

**API**: `GET /api/v1/admin/dashboard`

---

### Page 2: 会员管理 (`/admin/users`)

| 功能 | 说明 |
|------|------|
| 用户列表 | 表格：手机号(脱敏)、角色、注册时间、VIP到期、诊断次数 |
| 搜索 | 按手机号/角色筛选 |
| 修改角色 | 下拉切换 user / vip / admin |
| 设置 VIP 到期 | 日期选择器 |
| 禁用用户 | 开关 |

**API**:
```
GET    /api/v1/admin/users?phone=&role=&limit=20&offset=0
PUT    /api/v1/admin/users/{id}   → {"role": "vip", "vip_expires_at": "2027-01-01"}
DELETE /api/v1/admin/users/{id}
```

---

### Page 3: LLM 配置 (`/admin/llm`)

| 配置项 | 说明 |
|--------|------|
| 启用 AI | 开关（llm_enabled） |
| 供应商 | 下拉：DeepSeek / OpenAI / 通义千问 / 自定义 |
| API Key | 密码输入框（显示 ****，可点击查看） |
| 模型名 | 输入框（如 deepseek-chat、gpt-4o-mini、qwen-plus） |
| API Base URL | 输入框（自定义供应商时填写） |
| 测试连接 | 按钮 → 调用 LLM 发送测试消息，显示成功/失败 |
| AI 诊断兜底 | 开关（规则未命中时是否调 AI） |
| AI 报告生成 | 开关（是否用 AI 生成报告） |

**API**:
```
GET  /api/v1/admin/settings          → 获取所有设置
PUT  /api/v1/admin/settings          → 批量更新设置
POST /api/v1/admin/settings/test-llm → 测试 LLM 连接
```

**测试 LLM**：发送 `"请回复OK"` → 检查是否收到响应 → 返回 `{success: true, response: "OK", latency_ms: 350}`

---

### Page 4: 诊断记录 (`/admin/diagnoses`)

| 功能 | 说明 |
|------|------|
| 列表 | 时间、用户手机号、机型、分类、置信度、是否AI、是否付费 |
| 筛选 | 日期范围 / 分类 / 置信度范围 / 是否AI |
| 查看详情 | 展开：原始日志、命中规则、报告全文、AI 推理过程 |
| 导出 | CSV 导出 |

**API**: `GET /api/v1/admin/diagnoses?date_from=&date_to=&category=&limit=50`

---

### Page 5: 规则库查看 (`/admin/rules`)

| 功能 | 说明 |
|------|------|
| 规则列表 | 表格：规则ID、名称、优先级、分类、状态 |
| 搜索 | 按关键词/分类筛选 |
| 启用/禁用 | 切换 Active/Inactive |
| 查看详情 | 展开：全部字段 |

注意：规则数据存在 JSON 文件中，修改后需写回文件。

**API**:
```
GET  /api/v1/admin/rules
PUT  /api/v1/admin/rules/{rule_id}  → {"status": "Inactive"}
```

---

## 后端 API 路由

创建 `server/routes/admin.py`，所有接口需 `require_admin` 认证。

## 前端实现

### 管理后台独立布局
- 左侧导航栏：Dashboard / 会员 / LLM配置 / 诊断记录 / 规则库
- 顶部：管理员信息 + 退出
- 深色主题，与用户端风格一致

### 图表库
使用轻量图表库，推荐 `recharts`（React）或纯 CSS/SVG 实现简单图表

## 目录结构新增

```
server/routes/admin.py       ← 新增
frontend/src/
├── pages/
│   └── Admin/
│       ├── Dashboard.jsx
│       ├── Users.jsx
│       ├── LLMConfig.jsx
│       ├── Diagnoses.jsx
│       └── Rules.jsx
├── components/
│   └── AdminLayout.jsx
```

## 验收标准

1. 普通用户访问 `/admin` 被拒
2. Admin 可以看到 Dashboard 数据
3. Admin 可以修改用户角色为 VIP
4. LLM 配置保存后生效，测试连接按钮正常
5. 诊断记录可筛选和查看详情
6. 规则可启用/禁用
