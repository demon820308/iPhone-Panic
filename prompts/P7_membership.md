# Prompt: 会员系统

## 你的角色
你是后端 + 前端工程师。你的任务是为 iPhone Panic 诊断系统增加用户注册/登录和会员体系。

## 前置依赖
- `server/` 已有 FastAPI 后端 + SQLite
- `frontend/` 已有 Vite + React Web App
- 现有系统用 `X-User-Token`（localStorage 随机 ID）区分用户

## 会员体系设计

### 用户类型

| 类型 | 权限 | 获取方式 |
|------|------|---------|
| 游客 | 免费初筛（每日 3 次） | 不注册 |
| 注册用户 | 免费初筛（每日 10 次）+ 历史记录 | 手机号注册 |
| 付费会员 | 无限初筛 + 完整报告 + 维修师傅版 | 购买会员（后续对接支付） |

### 登录方式
- **手机号 + 验证码**（主要方式）
- 验证码暂用 mock（控制台打印），后期对接短信 API

## 后端实现

### 1. 数据库新增表

```sql
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    phone TEXT UNIQUE NOT NULL,
    nickname TEXT DEFAULT '',
    avatar_url TEXT DEFAULT '',
    role TEXT DEFAULT 'user',           -- "user" | "vip" | "admin"
    vip_expires_at DATETIME,            -- VIP 到期时间
    daily_usage_count INTEGER DEFAULT 0,
    last_usage_date TEXT,               -- "2026-05-09"
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    last_login_at DATETIME
);

CREATE TABLE IF NOT EXISTS verify_codes (
    phone TEXT PRIMARY KEY,
    code TEXT NOT NULL,
    expires_at DATETIME NOT NULL,
    attempts INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS user_tokens (
    token TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id),
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    expires_at DATETIME NOT NULL
);
```

### 2. API 端点

```
POST /api/v1/auth/send-code       发送验证码
POST /api/v1/auth/login            验证码登录（自动注册）
POST /api/v1/auth/logout           退出登录
GET  /api/v1/auth/me               获取当前用户信息
PUT  /api/v1/auth/me               更新昵称/头像
```

#### POST /api/v1/auth/send-code
```json
Request:  {"phone": "13800138000"}
Response: {"status": "ok", "message": "验证码已发送"}
```
- 生成 6 位随机数字
- 存入 verify_codes，5 分钟过期
- **暂时**：打印到服务端控制台（`print(f"[MOCK SMS] {phone}: {code}")`）
- **后期**：对接阿里云/腾讯云短信 API

#### POST /api/v1/auth/login
```json
Request:  {"phone": "13800138000", "code": "123456"}
Response: {"token": "xxx", "user": {"id": "...", "phone": "138****8000", "role": "user", "vip_expires_at": null}}
```
- 验证码正确 → 查找或创建用户 → 生成 token（7 天有效）
- 手机号脱敏显示

#### GET /api/v1/auth/me
```json
Headers: Authorization: Bearer {token}
Response: {"id": "...", "phone": "138****8000", "role": "user", "vip_expires_at": null, "daily_remaining": 7}
```

### 3. 认证中间件

创建 `server/middleware/auth.py`：

```python
from fastapi import Request, HTTPException

async def get_current_user(request: Request) -> dict | None:
    """从 Authorization header 提取 token，查询用户，返回 user dict 或 None"""

async def require_user(request: Request) -> dict:
    """必须登录，否则 401"""

async def require_vip(request: Request) -> dict:
    """必须是 VIP 或 admin，否则 403"""

async def require_admin(request: Request) -> dict:
    """必须是 admin，否则 403"""
```

### 4. 修改现有接口

- `POST /diagnose`：检查用户身份 → 游客每日 3 次 / 注册用户 10 次 / VIP 无限
- `GET /report/{id}/full`：需要 VIP 或单次付费
- `GET /history`：需要登录（用 user_id 替代 user_token）

### 5. 使用量控制

```python
def check_usage_limit(user: dict | None) -> bool:
    """
    游客（user=None）: 3次/天
    注册用户: 10次/天
    VIP/admin: 无限
    """
```

## 前端实现

### 1. 登录弹窗组件 `LoginModal`
- 输入手机号 → 点击"获取验证码" → 60 秒倒计时
- 输入验证码 → 点击"登录"
- 登录成功后 token 存 localStorage，刷新页面状态

### 2. 用户状态栏
- 未登录：显示"登录"按钮
- 已登录：显示手机号（脱敏）+ 会员标签 + "退出"
- VIP：金色 VIP 标签 + 到期日期

### 3. 使用次数提示
- 初筛页底部显示"今日剩余 X 次"
- 次数用完时弹窗提示登录/升级

### 4. 页面权限
- `/history` 需登录
- `/report/:id/full` 需 VIP

## 目录结构新增

```
server/
├── middleware/
│   └── auth.py
├── routes/
│   ├── auth.py         ← 新增
│   ├── diagnose.py     ← 修改（加认证）
│   ├── report.py       ← 修改（加认证）
│   └── history.py      ← 修改（用 user_id）
frontend/src/
├── components/
│   ├── LoginModal.jsx   ← 新增
│   └── UserBadge.jsx    ← 新增
```

## 验收标准

1. 手机号 + 验证码（mock）登录流程走通
2. 游客 3 次/天限制生效
3. 登录后 token 持久化，刷新不丢失
4. `/history` 未登录时跳转登录
5. 用户信息 API 返回脱敏手机号
