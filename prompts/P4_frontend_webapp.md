# Prompt: 前端 Web App 开发

## 你的角色
你是一个前端工程师。你的任务是用 Vite 构建 iPhone Panic 智能诊断系统的 Web App 前端，对接已有的后端 API。

## 项目背景
iPhone panic log 智能诊断系统。用户上传/粘贴 panic 日志或截图，系统自动分析并生成诊断报告。商业模式：免费初筛 → ¥9.9 解锁完整报告。

## 技术栈
- Vite + React（或 Vue 3，你擅长哪个用哪个）
- Vanilla CSS（CSS Variables 设计系统，不用 Tailwind）
- React Router / Vue Router
- fetch 或 axios 调用后端 API
- 后端地址：`http://localhost:8000`

## 设计风格
**深色科技风**，移动端优先响应式设计。参考以下 CSS 变量：

```css
:root {
  --color-primary: #2563eb;
  --color-primary-light: #60a5fa;
  --color-success: #10b981;   /* 高置信度-绿 */
  --color-warning: #f59e0b;   /* 中置信度-黄 */
  --color-danger: #ef4444;    /* 低置信度-红 */
  --bg-primary: #0f172a;
  --bg-card: #1e293b;
  --bg-input: #334155;
  --text-primary: #f1f5f9;
  --text-secondary: #94a3b8;
  --radius-md: 12px;
  --font-sans: 'Inter', 'PingFang SC', sans-serif;
  --font-mono: 'JetBrains Mono', monospace;
}
```

要求：卡片式布局、圆角、微动画（hover/transition）、关键词彩色标签、置信度进度条。

## 页面列表（共 7 个，按路由）

### 1. 首页 `/`
- Hero：标题"iPhone 重启故障智能诊断"，副标题"上传 panic 日志，自动生成维修建议"
- 主按钮"开始诊断" → `/upload`
- 次要按钮"查看历史" → `/history`
- 底部标签展示支持的类型：panic-full / panic-base / SMC / DCP / ANS / 基带 / Wi-Fi

### 2. 上传日志页 `/upload`
- 3 个 Tab：截图上传 | 文件上传 | 粘贴文本
- 截图：拖拽上传区，支持 JPEG/PNG，显示缩略预览
- 文件：支持 .ips / .txt
- 文本：textarea，placeholder "将 panic log 粘贴到此处..."
- 折叠教程"如何找到 panic 日志？"→ 设置→隐私与安全性→分析与改进→分析数据
- 按钮"开始识别" → 调用 API → loading → 跳转 `/confirm/:id`

API 调用：
- 截图 → `POST /api/v1/diagnose/image` (FormData)
- 文件 → `POST /api/v1/diagnose/file` (FormData)
- 文本 → `POST /api/v1/diagnose` (JSON)

### 3. 识别确认页 `/confirm/:id`
- 展示 API 返回的识别结果：日志类型、机型、iOS版本
- 关键词标签列表（彩色）
- panicString 摘要（monospace 代码块，命中关键词高亮）
- 如果是 OCR 输入，显示黄色警告"OCR 识别结果，请核对"
- 机型/iOS版本 可编辑（input 框）
- 按钮："确认，继续问诊" → `/questionnaire/:id`，"重新上传" → `/upload`

### 4. 问诊补充页 `/questionnaire/:id`
- 显示 API 返回的 `suggested_questions` 列表
- 通用问题（始终显示）：是否已备份？是否有多条 panic？
- 机型下拉选择（如未自动识别）
- 重启规律单选：固定3分钟 / 随机 / 充电时 / 插卡时 / 其他
- 维修史多选：换过屏幕 / 电池 / 尾插 / 前感 / 摄像头 / 进水 / 摔过
- 按钮"提交诊断" → `POST /api/v1/diagnose/:id/questionnaire` → `/result/:id`

### 5. 免费初筛页 `/result/:id`
- 结论卡片：故障分类（大字）+ 一级怀疑
- **置信度可视化**：彩色进度条（绿/黄/红）+ 分数 + 标签 + 证据等级
- 命中关键词标签
- 简要建议（备份 + 处理方向）
- **付费按钮**："解锁完整报告 ¥9.9"（醒目，旁边列出增量价值）
- "生成维修师傅版" 按钮
- 底部免责声明

### 6. 完整报告页 `/report/:id`
- 调用 `GET /api/v1/report/:id/full`
- 报告头：编号、时间、设备
- 分章节展示：初步结论 → 判断依据 → 现象匹配 → 处理顺序 → 风险提示
- 操作按钮："查看维修师傅版" / "提交维修反馈"（弹窗表单）/ "分享报告"
- 维修反馈表单：实际维修结果(textarea) + 是否复发(toggle) + 备注(textarea) → `POST /api/v1/report/:id/feedback`

### 7. 历史记录页 `/history`
- 搜索框（按机型/故障类型）
- 报告卡片列表：日期 + 机型 + 分类 + 状态标签（免费初筛/已解锁/已反馈）
- 点击 → 跳转到对应报告页
- 空状态："暂无诊断记录"
- 调用 `GET /api/v1/history`

## 用户流程

```
首页 → 上传页(截图/文件/文本) → 确认页 → 问诊页 → 免费初筛 → [付费] → 完整报告
                                                          ↓
                                                   维修师傅版
```

## 关键交互细节

1. **加载状态**：所有 API 调用显示 loading 动画（脉冲或骨架屏）
2. **关键词高亮**：日志文本中的命中关键词用 `<mark>` 标签包裹，不同分类用不同颜色
3. **置信度进度条**：score ≥75 绿色，50-74 黄色，<50 红色
4. **错误处理**：API 报错时显示友好错误提示，不展示原始错误
5. **响应式**：移动端全宽，桌面端居中最大宽度 680px

## 验收标准

1. `npm run dev` 启动后访问 `localhost:5173` 正常显示
2. 可完整走通：粘贴文本 → 确认 → 问诊 → 看到初筛结果
3. 移动端（375px宽）和桌面端（1440px宽）布局正常
4. 置信度进度条颜色与分数对应正确
5. 关键词高亮显示正确
