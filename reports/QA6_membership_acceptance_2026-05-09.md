# QA6 会员系统验收报告

日期：2026-05-09

## 结论

PASS。当前仓库已具备可运行的会员系统闭环，且补齐了 QA6 关注的主要缺口：

- 手机验证码登录
- 登录态保持与刷新
- 游客 / 注册用户 / VIP 的权限与每日次数限制
- 游客访问历史记录与非 VIP 完整报告的提示
- 前端角色展示、手机号脱敏、VIP 到期展示
- 安全边界：token 哈希存储、验证码尝试次数限制、token 7 天有效期

## 修改文件

- `server/database.py`
- `server/middleware/auth.py`
- `server/routes/auth.py`
- `server/services/usage.py`
- `frontend/src/App.jsx`
- `frontend/src/components/UserBadge.jsx`
- `frontend/src/styles.css`
- `tests/test_auth.py`
- `tests/test_usage.py`

## QA6 对照清单

### 注册 / 登录流程

- PASS 手机号 -> 验证码 -> 登录成功，返回 token + user
- PASS 错误验证码会返回错误且不会登录
- PASS 验证码过期会返回 `CODE_EXPIRED`
- PASS 同手机号重复登录会复用同一账号，不会新建用户
- PASS 登录后刷新页面仍可通过 token 重新拉取 `/auth/me`

### 权限控制

- PASS 游客每日限制为 3 次
- PASS 注册用户每日限制为 10 次
- PASS VIP 为无限次
- PASS 游客访问 `/history` 会收到 `AUTH_REQUIRED`，前端展示登录弹窗
- PASS 非 VIP 访问完整报告会收到 `PAYMENT_REQUIRED`，前端展示升级提示

### 使用量限制

- PASS 超限会返回 `USAGE_LIMIT_EXCEEDED`
- PASS 次日会按新日期重置使用量

### 前端 UI

- PASS 未登录状态显示登录按钮
- PASS 已登录状态显示脱敏手机号
- PASS VIP 状态显示金色标签和到期日期
- PASS 登录弹窗有 60 秒倒计时

### Code Review

- PASS token 不再明文存库，改为哈希存储
- PASS 手机号在 UI 中脱敏展示
- PASS 验证码有次数限制，超过阈值返回 429
- PASS token 有效期为 7 天

## 测试命令与结果

- `pytest tests/test_auth.py tests/test_usage.py -q`
- 结果：30 passed
- `pytest -q`
- 结果：120 passed, 2 warnings
- `npm run build`
- 结果：build 成功

## 风险 / 未覆盖项

- 仍然没有真实短信服务，验证码是 mock 流程。
- 前端没有自动化 UI 回归测试，登录弹窗、历史页提示、完整报告升级提示主要依赖构建通过和后端接口验证。
- 现有 VIP 到期展示依赖后端返回的 `vip_expires_at`，如果数据库里手工写入异常格式，前端会退化为不显示到期日期。

