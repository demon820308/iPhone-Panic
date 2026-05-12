# Prompt: Gold Test Set 构建

## 你的角色
你是一个测试工程师/数据标注员。你的任务是从已有案例库中挑选典型案例，构建诊断引擎的端到端测试数据集。

## 前置依赖
`data/cases/` 目录下有 5 个 JSON 案例文件，共 1020 条标注案例。每条案例包含：panic 关键词、故障分类、怀疑原因、检测步骤、置信度等字段。

## 任务
从 1020 条案例中挑选 **80 条**，构建 `tests/gold_test_set.json`。

### 选取标准
覆盖所有故障大类，每类至少 5 条：

| 故障分类 | 最少条数 | 选取要点 |
|---------|---------|---------|
| 传感器/热管理（thermalmonitord/Missing sensor）| 10 | 覆盖 PRS0/mic1/mic2/TG0B 等不同 sensor |
| SMC PANIC / sensor array | 8 | 覆盖 iPhone 13-16 不同机型 |
| DCP/显示链路 | 8 | DCP PANIC / MIPIDSI / iomfb |
| NAND/ANS/存储 | 8 | ANS2 / NAND / link down |
| 基带/无服务 | 8 | panic-base / AppleBaseband |
| Wi-Fi/蓝牙/PCIe | 8 | AppleBCMWLAN / PCIe |
| AOP/I2C/外设总线 | 5 | AOP PANIC / i2c |
| 电源/过温 | 5 | AppleSocHot / PMU |
| 软件/Jetsam | 5 | JetsamEvent（无硬件关键词）|
| 信息不足/误识别 | 5 | 缺 panicString、单截图等 |
| 多规则冲突 | 5 | 同时命中多个方向 |
| 特殊机型（iPhone 7及以下）| 5 | Audio IC / Touch Disease |

### 输出格式

`tests/gold_test_set.json`：
```json
[
  {
    "test_id": "GT-001",
    "source_case_id": "原始案例ID",
    "source_file": "iphone11_15.json",
    "input_text": "模拟的 panic 日志文本（根据案例中的关键词构造）",
    "expected_log_type": "panic-full",
    "expected_category": "传感器/热管理",
    "expected_primary_suspect": "尾插/充电口排线",
    "expected_rule_id_pattern": "V2-R00xx",
    "expected_confidence_min": 70,
    "expected_confidence_max": 95,
    "expected_evidence_level": "A",
    "expected_keywords": ["thermalmonitord", "Missing sensor(s)", "PRS0"],
    "notes": "经典三分钟重启案例"
  }
]
```

### input_text 构造规则
案例库中没有原始日志全文，需要根据案例的关键词字段构造模拟日志。格式：

```
panic(cpu 0 caller 0xffffff80xxxxx): 
"thermalmonitord" - Loss of or failure to reach service: com.apple.iokit.IOHIDEvent.service (Missing sensor(s): PRS0)
Product: iPhone12,1
OS Version: iPhone OS 17.4 (21E219)
Kernel Version: Darwin Kernel Version 23.4.0
```

根据案例中的关键词和机型信息拼装即可，不要求完全真实，但要保证关键词能被引擎正确提取。

## 验收标准
1. 80 条测试用例，覆盖上表所有类别
2. 每条用例的 expected 字段完整
3. JSON 格式正确，可被 `json.load()` 解析
