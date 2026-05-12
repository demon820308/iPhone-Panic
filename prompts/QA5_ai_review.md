# QA Prompt: AI 集成验收

## 验收对象
`engine/llm_service.py` + 诊断流程中的 AI 集成 + AI 生成的报告

## 功能测试

### AI 关闭时（settings 中 llm_enabled=false）
- [ ] 系统与之前完全一致，使用规则 + 模板
- [ ] 无 AI 相关报错

### AI 开启时

#### 诊断兜底
- [ ] 高置信度日志（thermalmonitord+PRS0）：规则引擎出结果，AI 不参与诊断逻辑
- [ ] 低置信度日志：AI 兜底，返回合理的 category 和 suspect
- [ ] 完全无法匹配的文本（"手机总是重启"）：AI 给出推理，不返回"无法判断"
- [ ] AI API 超时/失败：优雅降级为规则 + 模板，不崩溃

#### 报告生成
- [ ] AI 生成的报告是苹果 Genius Bar 风格：专业、简洁、有结构
- [ ] 免费版报告不含详细维修步骤
- [ ] 完整版报告包含具体维修建议
- [ ] 维修师傅版使用专业术语

#### LLM 切换
- [ ] DeepSeek 配置可用
- [ ] OpenAI 配置可用（如有 key）
- [ ] 通义千问配置可用（如有 key）

### Code Review
- [ ] API key 不在日志中打印
- [ ] 超时设置合理（≤30s）
- [ ] 降级逻辑完整（AI 失败不影响主流程）

## 输出：验收报告（PASS/FAIL + AI 生成的报告样本截图）
