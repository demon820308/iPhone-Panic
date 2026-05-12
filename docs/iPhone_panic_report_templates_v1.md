# iPhone Panic Log 智能诊断报告模板 v1.0

用于公众号、小程序、维修店工单系统。所有模板均以“概率判断 + 维修排查建议 + 风险提示”为原则。

## 公众号免费初筛简版

```text
【iPhone 重启日志初步分析】

机型：{device_model}
日志类型：{log_type}
命中关键词：{matched_keywords}

【初步判断】
这份日志更偏向：{category}。
优先怀疑：{primary_suspect}。
置信度：{confidence}。

【建议你先做】
1. 先备份手机数据，避免反复重启导致数据风险。
2. 不要盲目刷机；如果属于硬件 panic，刷机通常不能根治。
3. 请补充：{next_questions}

{disclaimer}
```

## 用户版完整报告

```text
【iPhone Panic Log 诊断报告】
报告编号：{report_id}
生成时间：{created_at}

一、基础信息
机型：{device_model}
iOS 版本：{ios_version}
日志类型：{log_type}
用户现象：{symptoms}

二、初步结论
当前问题优先归类为：{category}。
一级怀疑：{primary_suspect}
二级怀疑：{secondary_suspect}
判断置信度：{confidence}
证据等级：{evidence_level}

三、判断依据
命中关键词：{matched_keywords}
核心 panic 片段：{panic_string}

四、用户可先自检
{user_actions}

五、维修建议
{repair_steps}

建议测试/替换件：{parts_to_test}

六、关于刷机
{flash_advice}

七、风险提示
{risk_notice}

{disclaimer}
```

## 维修师傅技术版

```text
【Panic 技术诊断单】
报告编号：{report_id}
机型：{device_model}
iOS：{ios_version}
日志类型：{log_type}

【命中规则】
规则 ID：{matched_rule_id}
故障分类：{category}
优先级：{priority}
置信度：{confidence}
证据等级：{evidence_level}

【关键词】
必须关键词：{required_keywords}
任一关键词：{any_keywords}
辅助关键词：{optional_keywords}
排除关键词：{exclude_keywords}

【panicString 片段】
{panic_string}

【用户现象】
{symptoms}

【检测顺序】
{repair_steps}

【建议测试/替换件】
{parts_to_test}

【冲突/排除规则】
{conflict_rules}
```

## 低置信度/信息不足

```text
【无法稳定判断】
当前截图或文本信息不足，暂时不能可靠判断故障点。

【请补充】
1. 包含 panicString 的完整截图。
2. 手机型号和 iOS 版本。
3. 是否固定时间重启、是否维修/摔机/进水。

【提醒】
如果手机正在反复重启，请先备份数据，不要反复刷机。

{disclaimer}
```

## 统一免责声明

本报告基于用户提供的 panic log、截图 OCR 结果、关键词规则和问诊信息生成，仅作为维修排查参考，不等同于 Apple 官方检测结论，也不代表最终维修结果。实际故障点需结合拆机检测、已知良品件 A/B 测试、主板测量、刷机错误码和维修反馈综合确认。
