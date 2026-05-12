# Prompt: AI/LLM 集成 — 诊断辅助 + 报告生成

## 你的角色
你是后端工程师。你的任务是在已有的规则引擎基础上集成 LLM，实现两个功能：
1. 规则引擎未命中或低置信度时，AI 做兜底诊断
2. 所有诊断报告由 AI 生成，风格模仿苹果官方 Genius Bar 诊断报告

## 前置依赖
- `engine/` 目录下已有完整的规则引擎
- `server/` 目录下已有 FastAPI 后端
- `data/rules_v2.json` 有 119 条诊断规则

## 架构设计

```
用户日志 → 规则引擎 → confidence ≥ 70? 
                          ├── Yes → AI 生成报告（基于规则结果）
                          └── No / 未命中 → AI 兜底诊断 → AI 生成报告
```

## 需要实现的模块

### 1. `engine/llm_service.py` — LLM 调用封装

支持多个 LLM 提供商，通过配置切换：

```python
class LLMService:
    def __init__(self, provider: str, api_key: str, model: str, base_url: str = ""):
        """
        provider: "deepseek" | "openai" | "qwen" | "custom"
        """
    
    async def chat(self, system_prompt: str, user_prompt: str, temperature: float = 0.3) -> str:
        """调用 LLM，返回文本"""
    
    async def diagnose_fallback(self, raw_text: str, parsed_log: ParsedLog, keyword_hits: list) -> dict:
        """AI 兜底诊断，返回 {category, primary_suspect, secondary_suspect, confidence_note, risk_level}"""
    
    async def generate_report(self, diagnosis_data: dict, report_type: str) -> str:
        """AI 生成苹果风格报告"""
```

**通用 API 调用**（所有支持 OpenAI 兼容接口的 LLM）：
```python
import httpx

async def _call_api(self, messages: list[dict]) -> str:
    url = self.base_url + "/chat/completions"
    headers = {"Authorization": f"Bearer {self.api_key}"}
    body = {"model": self.model, "messages": messages, "temperature": 0.3}
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(url, json=body, headers=headers)
        return resp.json()["choices"][0]["message"]["content"]
```

**预设 base_url**：
- deepseek: `https://api.deepseek.com/v1`
- openai: `https://api.openai.com/v1`
- qwen: `https://dashscope.aliyuncs.com/compatible-mode/v1`
- custom: 用户在管理后台自填

### 2. AI 兜底诊断的 System Prompt

```
你是一位资深的 iPhone 硬件维修工程师，精通 iOS panic 日志分析。

用户提供了一段 iPhone panic 日志，我们的规则引擎无法给出高置信度的判断。
请你分析这段日志，给出以下结论（JSON 格式）：

{
  "category": "故障分类（如：传感器/热管理、显示/触控、存储/NAND、基带/无服务等）",
  "primary_suspect": "一级怀疑的硬件组件",
  "secondary_suspect": "二级怀疑",
  "reasoning": "你的推理过程（100字内）",
  "risk_level": "高/中/低",
  "confidence_note": "对这个判断的把握程度说明"
}

参考知识（我们的规则库中的关键词和分类）：
{rules_summary}

注意：
- 如果实在无法判断，请诚实说明，不要编造
- 优先考虑硬件故障（iPhone panic 日志大部分与硬件相关）
- 注意 sensor 值、关键进程名、panic 类型之间的关联
```

### 3. AI 报告生成的 System Prompt

```
你是 Apple Genius Bar 的高级技术顾问。请根据以下诊断数据，生成一份专业的设备诊断报告。

报告风格要求：
- 模仿苹果官方服务报告的专业、简洁、权威感
- 使用苹果风格的排版：清晰的标题层级、简洁的技术描述
- 语气：专业但不冰冷，给用户信心
- 中文撰写，技术术语保留英文原名

报告结构：
1. 📱 设备诊断摘要（一句话结论）
2. 🔍 分析详情（发现了什么、判断依据）
3. ⚠️ 风险评估（是否需要紧急处理、数据是否有风险）
4. 🛠️ 建议处理方案（按优先级排列的维修步骤）
5. 💡 补充说明（注意事项、自检建议）

诊断数据：
- 设备: {device_model}
- 系统: iOS {ios_version}
- 日志类型: {log_type}
- 故障分类: {category}
- 一级怀疑: {primary_suspect}
- 二级怀疑: {secondary_suspect}
- 命中关键词: {keywords}
- 置信度: {confidence_score} ({confidence_label})
- 证据等级: {evidence_level}

{report_type_instruction}
```

**report_type_instruction 根据报告类型**：
- `free_triage`: "这是免费初筛报告，只给出摘要和大方向，不展示详细维修步骤。末尾提示用户可解锁完整报告。"
- `user_full`: "这是完整报告，给出所有细节和具体的维修建议。"
- `technician`: "这是维修师傅版，使用专业术语，包含具体检测点位、自检步骤、推荐测试件顺序。"

### 4. 集成到诊断流程

修改 `engine/diagnosis_engine.py`，增加 AI 层：

```python
class DiagnosisEngine:
    def __init__(self, data_dir="data/", llm_service=None):
        self._loader = DataLoader(data_dir)
        self._llm = llm_service  # 可为 None（纯规则模式）
    
    async def diagnose(self, raw_text, template_type="free_triage_v2", questionnaire=None):
        # 1-5 步不变（规则引擎）
        ...
        
        # 新增：AI 兜底
        if self._llm and (not matched or confidence.score < 70):
            ai_result = await self._llm.diagnose_fallback(raw_text, parsed, keyword_hits)
            # 合并 AI 结果到 resolved
        
        # 新增：AI 生成报告（替代模板填充）
        if self._llm:
            report_content = await self._llm.generate_report(diagnosis_data, template_type)
        else:
            report_content = generate_report(...)  # 回退到模板
```

### 5. 修改 API 路由

修改 `server/routes/diagnose.py`：
- 从配置中读取 LLM 设置
- 如果 LLM 已配置，使用 AI 增强流程
- 如果未配置（无 API key），回退到纯规则 + 模板

### 6. LLM 配置存储

在 `server/database.py` 中增加配置表：

```sql
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

预设 key：
- `llm_provider`: "deepseek" | "openai" | "qwen" | "custom"
- `llm_api_key`: API 密钥（加密存储）
- `llm_model`: 模型名（如 "deepseek-chat"）
- `llm_base_url`: 自定义 API 地址
- `llm_enabled`: "true" | "false"

提供读写函数：`get_setting(key)` / `set_setting(key, value)`

## 验收标准

1. LLM 未配置时：系统完全正常运行（纯规则 + 模板），不报错
2. LLM 配置后：
   - 高置信度诊断：结果与纯规则一致，报告由 AI 生成
   - 低置信度/未命中：AI 给出兜底诊断 + AI 报告
3. AI 生成的报告具有苹果官方诊断风格
4. 支持 DeepSeek / OpenAI / 通义千问 三种 provider 切换
5. API 超时（>30s）时优雅降级为模板报告
