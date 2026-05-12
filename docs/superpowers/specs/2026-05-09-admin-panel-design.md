# Admin Panel Design Spec

## Overview

Build an admin panel for the iPhone Panic diagnostic system. Admins can view dashboard stats, manage users, configure LLM settings, browse diagnosis records, and toggle rules. The panel uses a dark-themed sidebar layout separate from the user-facing app.

## Architecture

### Backend

Single new route file: `server/routes/admin.py`. All endpoints require `require_admin` dependency. No new database tables — uses existing `users`, `diagnoses`, `settings` tables.

### Frontend

Separate `frontend/src/admin/` directory with its own layout component. AdminLayout wraps all admin routes and handles auth gating. recharts library for dashboard charts.

### File Structure

```
server/
├── routes/admin.py              ← NEW: all admin API endpoints
├── seed_admin.py                ← NEW: CLI script to create admin user
├── database.py                  ← MODIFY: add admin query helpers
└── main.py                      ← MODIFY: register admin router

frontend/
├── src/
│   ├── admin/
│   │   ├── AdminLayout.jsx      ← NEW: sidebar + auth guard
│   │   ├── Dashboard.jsx        ← NEW: stats + charts
│   │   ├── Users.jsx            ← NEW: user management
│   │   ├── LLMConfig.jsx        ← NEW: LLM settings
│   │   ├── Diagnoses.jsx        ← NEW: diagnosis records
│   │   └── Rules.jsx            ← NEW: rules viewer
│   ├── admin.css                ← NEW: admin theme styles
│   ├── App.jsx                  ← MODIFY: add /admin routes
│   └── api.js                   ← MODIFY: add admin API functions
└── package.json                 ← MODIFY: add recharts dependency
```

## Backend API

All endpoints prefixed with `/api/v1/admin`. All require `Authorization: Bearer <token>` for an admin user.

### Dashboard

```
GET /api/v1/admin/dashboard
```

Response:
```json
{
  "today_diagnoses": 42,
  "total_diagnoses": 1284,
  "total_users": 356,
  "vip_users": 28,
  "today_ai_calls": 15,
  "trend": [
    {"date": "2026-05-03", "count": 35},
    {"date": "2026-05-04", "count": 42}
  ],
  "categories": [
    {"category": "硬件故障", "count": 120},
    {"category": "软件冲突", "count": 85}
  ],
  "top_rules": [
    {"rule_id": "R001", "name": "NAND故障", "hits": 45},
    {"rule_id": "R002", "name": "基带重启", "hits": 32}
  ],
  "conversion": {
    "free_users": 328,
    "vip_users": 28,
    "rate": 7.87
  }
}
```

Implementation:
- `today_diagnoses`: `SELECT COUNT(*) FROM diagnoses WHERE date(created_at) = date('now')`
- `total_diagnoses`: `SELECT COUNT(*) FROM diagnoses`
- `total_users`: `SELECT COUNT(*) FROM users`
- `vip_users`: `SELECT COUNT(*) FROM users WHERE role = 'vip' AND vip_expires_at > datetime('now')`
- `today_ai_calls`: `SELECT COUNT(*) FROM diagnoses WHERE date(created_at) = date('now') AND (ai_fallback_used = 1 OR ai_report_used = 1)`
- `trend`: `SELECT date(created_at) as date, COUNT(*) as count FROM diagnoses WHERE created_at >= date('now', '-6 days') GROUP BY date(created_at)`
- `categories`: `SELECT category, COUNT(*) as count FROM diagnoses WHERE category IS NOT NULL GROUP BY category ORDER BY count DESC`
- `top_rules`: Query `matched_rules` JSON field, parse and count rule IDs across diagnoses from the last 30 days only (bounded scan). Cache the result in the settings table with a 5-minute TTL to avoid repeated JSON parsing on every dashboard load.
- `conversion`: Derived from user counts

### Users

```
GET /api/v1/admin/users?phone=&role=&limit=20&offset=0
```

Response:
```json
{
  "total": 356,
  "items": [
    {
      "id": "uuid",
      "phone": "138****8000",
      "role": "user",
      "created_at": "2026-05-01T10:00:00",
      "vip_expires_at": null,
      "diagnosis_count": 5
    }
  ]
}
```

```
PUT /api/v1/admin/users/{id}
Body: {"role": "vip", "vip_expires_at": "2027-01-01"}
```

Valid roles: `user`, `vip`, `admin`, `disabled`. Setting role to `disabled` prevents login.

Validation rules:
- When `role` is `vip`, `vip_expires_at` is required and must be a future date
- When `role` is `user` or `admin`, `vip_expires_at` is ignored (set to null)
- Cannot change own role (must use a different admin account)
- Cannot disable or demote the last admin (must have at least one admin with `role = 'admin'`)

Error responses:
- `400 INVALID_VIP_EXPIRY` — missing or past expiry date for VIP role
- `400 CANNOT_SELF_MODIFY` — admin trying to change own role
- `400 LAST_ADMIN` — would leave zero admin users

```
DELETE /api/v1/admin/users/{id}
```

Soft delete: sets role to `disabled`. Same guards as PUT (cannot self-disable, cannot disable last admin).

### Settings

```
GET /api/v1/admin/settings
```

Returns all settings from the `settings` table merged with computed fields:
```json
{
  "llm_enabled": true,
  "llm_provider": "deepseek",
  "llm_api_key": "sk-****abcd",
  "llm_model": "deepseek-chat",
  "llm_base_url": "",
  "ai_fallback_enabled": true,
  "ai_report_enabled": true
}
```

```
PUT /api/v1/admin/settings
Body: {
  "llm_enabled": true,
  "llm_provider": "deepseek",
  "llm_api_key": "sk-xxxx",
  "llm_model": "deepseek-chat",
  "llm_base_url": "",
  "ai_fallback_enabled": true,
  "ai_report_enabled": true
}
```

Partial updates supported — only provided fields are saved. Fields not included in the request body remain unchanged. Calls `invalidate_engine_cache()` after any LLM-related field changes (`llm_enabled`, `llm_provider`, `llm_api_key`, `llm_model`, `llm_base_url`).

```
POST /api/v1/admin/settings/test-llm
```

Sends "请回复OK" to the configured LLM. Returns:
```json
{"success": true, "response": "OK", "latency_ms": 350}
```

or on failure:
```json
{"success": false, "error": "Connection timeout"}
```

### Diagnoses

```
GET /api/v1/admin/diagnoses?date_from=&date_to=&category=&ai_only=&limit=50&offset=0
```

Response:
```json
{
  "total": 1284,
  "items": [
    {
      "id": "uuid",
      "created_at": "2026-05-09T10:30:00",
      "user_phone": "138****8000",
      "device_model": "iPhone 13",
      "category": "硬件故障",
      "confidence_score": 85,
      "ai_fallback_used": false,
      "ai_report_used": false,
      "is_paid": false,
      "raw_input": "...",
      "matched_rules": ["R001"],
      "report_free": "...",
      "report_full": "..."
    }
  ]
}
```

Detail fields (`raw_input`, `matched_rules`, `report_free`, `report_full`) are included in the list response for simplicity — the frontend shows them in an expandable row.

### Rules

```
GET /api/v1/admin/rules?keyword=&category=
```

Reads from `data/rules_v2.json`. Returns:
```json
{
  "items": [
    {
      "rule_id": "R001",
      "name": "NAND故障检测",
      "priority": 1,
      "category": "硬件故障",
      "status": "Active",
      "primary_suspect": "NAND闪存",
      "keywords": ["nand", "flash"]
    }
  ]
}
```

```
PUT /api/v1/admin/rules/{rule_id}
Body: {"status": "Inactive"}
```

Only allows toggling `status` between `Active` and `Inactive`. Uses atomic write: reads the JSON file, modifies in memory, writes to a temp file, then renames (atomic on most filesystems). This prevents data loss from concurrent edits. Rule creation and deletion are out of scope — the rule set is managed externally as JSON files.

## Frontend Pages

### AdminLayout

- Checks admin role via `GET /api/v1/auth/me` on mount
- Non-admin users redirected to `/`
- Left sidebar: 220px, dark background (#1a1a2e)
- Nav items: Dashboard, 会员管理, LLM 配置, 诊断记录, 规则库
- Top bar: admin phone number + logout button
- Uses React Router `<Outlet />` for child routes

### Dashboard

- 4 stat cards in a grid: today's diagnoses, total, users, VIP
- recharts `LineChart` for 7-day trend
- recharts `PieChart` for category distribution
- recharts `BarChart` for top 10 rules
- Simple CSS bar for conversion funnel

### Users

- Table with columns: Phone, Role, Registered, VIP Expiry, Diagnosis Count
- Search bar for phone filter + role dropdown
- Edit button opens modal: role dropdown + date picker for VIP expiry
- Disable button with confirmation

### LLM Config

- Toggle: Enable AI
- Dropdown: Provider (DeepSeek / OpenAI / 通义千问 / Custom)
- Password input: API Key (masked, click to reveal)
- Text input: Model name
- Text input: Base URL (shown when provider = Custom)
- Toggle: AI fallback enabled
- Toggle: AI report generation
- Test button: sends test message, shows result + latency
- Save button

### Diagnoses

- Table with columns: Time, Phone, Device, Category, Confidence, AI, Paid
- Filters: date range, category dropdown, AI toggle
- Expandable rows showing: raw log, matched rules, free report, full report
- Export CSV button: client-side generation from the currently displayed (filtered) results only. Columns: ID, Time, Phone, Device, iOS, Category, Primary Suspect, Confidence, AI Used, Paid. Maximum 1000 rows per export — if results exceed this, show a warning suggesting server-side export (out of scope for this iteration).

### Rules

- Table with columns: Rule ID, Name, Priority, Category, Status
- Search by keyword + category filter
- Toggle switch for Active/Inactive per rule
- Expandable row showing all rule fields (read-only)

## Access Control

- Backend: `require_admin` on every `/api/v1/admin/*` endpoint
- Frontend: AdminLayout checks role on mount, redirects non-admin
- Admin nav link shown in user nav bar only if user is admin — uses the existing auth state from `UserBadge`/`getMe()` which already stores the user's role in memory

## CLI Seed Script

`server/seed_admin.py`:
```bash
python -m server.seed_admin 13800000000
```

Finds user by phone or creates one, sets role to "admin".

## Dependencies

- `recharts` (~40KB gzipped) — Dashboard charts. Admin module should be lazy-loaded via `React.lazy()` so recharts doesn't bloat the user-facing bundle.

## VIP Definition

VIP users are defined as `role = 'vip' AND vip_expires_at > datetime('now')`. This applies consistently across:
- Dashboard `vip_users` stat
- Users list effective role display
- Usage limit checks in `server/services/usage.py`

Users with `role = 'vip'` but expired `vip_expires_at` are treated as regular users. The frontend auth state (`getMe()` response) already handles this — `role` is downgraded to `"user"` when VIP is expired.

## Styling

- Dark theme using CSS custom properties
- Consistent with existing `styles.css` design tokens
- Separate `admin.css` file imported by AdminLayout
- Color scheme: indigo primary, emerald success, amber warning, red danger

## Error Handling

- All API errors use existing `api_error()` helper with consistent `{error: {code, message}}` format
- Frontend shows inline error messages
- Loading states with skeleton placeholders
- Confirmation dialogs for destructive actions (disable user)

Admin-specific error scenarios:
- **Settings PUT**: If `invalidate_engine_cache()` fails (should not happen in practice), log the error but still return success — the cache will self-heal on next request
- **Rules PUT**: If the JSON file is locked or corrupt, return `500 RULE_FILE_ERROR` with a message to retry. Use try/except around file operations with clear error messages
- **Dashboard**: If any aggregation query fails, return partial data with a `warnings` array rather than failing the entire endpoint
- **Test LLM**: Timeout after 10 seconds. Return `{success: false, error: "timeout"}` — never block the admin UI

## Testing

- Backend: pytest for each admin endpoint (auth check, data accuracy, pagination, error cases)
- Frontend: Manual verification against acceptance criteria. Automated frontend tests are intentionally out of scope for this iteration — the admin panel is internal-facing with low traffic, and the backend tests cover the critical logic paths.

## Acceptance Criteria

1. Non-admin user visiting `/admin` is redirected to home
2. Admin sees Dashboard with real data from the database
3. Admin can change a user's role to VIP with expiry date
4. LLM config saves and test connection works
5. Diagnosis records are filterable and expandable
6. Rules can be toggled Active/Inactive
