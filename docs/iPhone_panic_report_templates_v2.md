# iPhone Panic Log 诊断报告模板 V2

适用于微信公众号、小程序、维修店工单系统。V2 重点加入规则命中详情、置信度、证据等级、冲突降权、自动追问和维修反馈闭环。

## 变量字典

- `{report_id}`：报告编号
- `{created_at}`：生成时间
- `{device_model}`：用户机型
- `{product_type}`：ProductType，例如 iPhone15,2
- `{ios_version}`：系统版本
- `{kernel_version}`：内核版本
- `{log_type}`：panic-full/panic-base/JetsamEvent/未知
- `{log_count}`：日志数量
- `{panic_string_brief}`：panicString 用户版摘要
- `{panic_string_full}`：panicString 完整原文
- `{matched_rule_id}`：命中规则 ID
- `{rule_priority}`：规则优先级 P0-P3
- `{category}`：故障分类
- `{matched_keywords}`：命中关键词摘要
- `{matched_keywords_detail}`：命中关键词详情
- `{required_keywords_hit}`：必须关键词命中列表
- `{optional_keywords_hit}`：任一关键词命中列表
- `{helper_keywords_hit}`：辅助关键词命中列表
- `{exclude_keywords_hit}`：排除关键词命中列表
- `{conflict_rules}`：冲突规则列表
- `{primary_suspect}`：一级怀疑原因
- `{secondary_suspect}`：二级怀疑原因
- `{third_suspect}`：三级怀疑原因
- `{confidence_score}`：内部置信度 0-100
- `{confidence_label}`：高/中/低
- `{evidence_level}`：证据等级 A-D
- `{symptoms}`：用户描述现象
- `{symptom_match_level}`：现象匹配度
- `{symptom_match_reason}`：现象匹配说明
- `{backup_advice}`：备份建议
- `{flash_advice}`：用户版刷机建议
- `{flash_advice_technical}`：维修版刷机建议
- `{user_self_check}`：用户自查步骤
- `{repair_steps_user_friendly}`：用户可理解维修步骤
- `{repair_steps_technical}`：维修师傅检测顺序
- `{parts_to_test}`：建议 A/B 测试部件
- `{avoid_actions}`：不建议操作
- `{risk_notice}`：风险提示
- `{next_questions}`：自动追问问题
- `{disclaimer}`：免责声明
- `{verified_repair_result}`：实际维修结果回填
- `{recurrence_status}`：复发状态
- `{technician_notes}`：维修备注

## 通用模板

### free_triage_v2

```text
【iPhone 重启日志初步分析】

机型：{device_model}
系统：{ios_version}
日志类型：{log_type}
命中规则：{matched_rule_id}｜{rule_priority}
命中关键词：{matched_keywords}

【初步结论】
根据当前日志特征，优先归类为：{category}。
一级怀疑：{primary_suspect}
二级怀疑：{secondary_suspect}
置信度：{confidence_label}（内部评分：{confidence_score}/100，证据等级：{evidence_level}）

【你现在先做】
1. {backup_advice}
2. {flash_advice}
3. 请补充：{next_questions}

【重要提示】
本结果是基于 panic log 的初步筛查，不等同于最终维修结论。最终需要结合拆机检测、已知良品件测试和主板测量确认。
```

### user_full_v2

```text
【iPhone Panic Log 完整诊断报告】

报告编号：{report_id}
生成时间：{created_at}
设备信息：{device_model} / {product_type} / {ios_version}
日志类型：{log_type}
样本数量：{log_count}

【一、初步结论】
这次日志主要命中“{category}”方向。系统优先怀疑：{primary_suspect}。
备选方向：{secondary_suspect}；{third_suspect}。
置信度：{confidence_label}，证据等级：{evidence_level}。

【二、为什么这样判断】
日志中出现了以下关键字段：
{matched_keywords_detail}
其中核心 panic 片段为：
{panic_string_brief}

【三、与你描述现象的匹配情况】
你描述的现象：{symptoms}
匹配度：{symptom_match_level}
说明：{symptom_match_reason}

【四、建议处理顺序】
1. 先做数据安全处理：{backup_advice}
2. 用户自查：{user_self_check}
3. 维修检测顺序：{repair_steps_user_friendly}
4. 不建议操作：{avoid_actions}

【五、维修风险提示】
{risk_notice}

【六、还需要补充的信息】
{next_questions}

【免责声明】
{disclaimer}
```

### technician_v2

```text
【维修师傅技术版报告】

报告编号：{report_id}
机型/标识：{device_model} / {product_type}
系统/内核：{ios_version} / {kernel_version}
日志类型：{log_type}
panicString：
{panic_string_full}

【规则命中】
Rule ID：{matched_rule_id}
Priority：{rule_priority}
Category：{category}
Evidence：{evidence_level}
Confidence：{confidence_score}/100
Required Keywords Hit：{required_keywords_hit}
Any Keywords Hit：{optional_keywords_hit}
Helper Keywords Hit：{helper_keywords_hit}
Exclude Keywords Hit：{exclude_keywords_hit}
Conflict Rules：{conflict_rules}

【技术判断】
一级怀疑：{primary_suspect}
二级怀疑：{secondary_suspect}
三级怀疑：{third_suspect}
排除/降权说明：{exclusion_reason}

【建议检测顺序】
{repair_steps_technical}

【建议 A/B 测试部件】
{parts_to_test}

【刷机建议】
{flash_advice_technical}

【回填字段】
实际维修结果：{verified_repair_result}
是否复发：{recurrence_status}
备注：{technician_notes}
```

### low_confidence_v2

```text
【当前日志信息不足，暂不建议下结论】

已识别信息：
- 机型：{device_model}
- 日志类型：{log_type}
- 可见关键词：{visible_keywords}

【为什么不能直接判断】
{low_confidence_reason}

【请补充】
1. 上传完整 panic-full 日志，最好不是单张截图。
2. 连续上传最近 3-5 条 panic 记录。
3. 补充维修史：是否换过屏、电池、尾插、前感、摄像头，是否进水或摔过。
4. 补充重启规律：固定 3 分钟、锁屏、亮屏、充电、插卡、拍照、打游戏，还是随机。

【临时建议】
先备份数据；不要反复刷机；不要在未确认前批量更换配件。

{disclaimer}
```

### conflict_v2

```text
【检测到多条规则冲突，需要人工复核】

命中主规则：{matched_rule_id} - {category}
冲突规则：{conflict_rules}
冲突关键词：{conflict_keywords}

【系统处理】
当前已将置信度从 {original_confidence} 下调到 {adjusted_confidence}。
优先建议：{conflict_resolution_advice}

【下一步】
请上传多条原始 panic 日志，或让维修师傅按“先外设、后主板、先高频、后低频”的顺序排查。
```

### multi_log_v2

```text
【多条 Panic 日志聚合分析】

共读取日志：{log_count} 条
有效 panic：{valid_panic_count} 条
重复命中最多分类：{dominant_category}
一致性：{consistency_level}

【聚合结果】
1. 高频关键词：{top_keywords}
2. 高频规则：{top_rules}
3. 不一致日志：{outlier_logs}

【结论】
如果多条日志连续命中同一硬件模块，维修优先级应高于单条截图判断。
本次优先怀疑：{primary_suspect}
检测顺序：{repair_steps_user_friendly}

【注意】
如果同一设备同时出现存储、基带、传感器、watchdog 等多个方向，需要优先判断是否存在主板供电、进水腐蚀或维修后排线接触问题。
```


## 专项故障模板

### three_min_sensor

```text
【三分钟重启 / 传感器方向】

命中字段：{matched_keywords}
常见表现：开机后约 180 秒重启、锁屏后重启、待机重启、日志出现 thermalmonitord / Missing sensor(s)。

优先怀疑：{primary_suspect}
常见部件：尾插/充电口排线、麦克风排线、电池数据线、前感/环境光、无线充/温度传感器。

检测建议：
1. 先确认是否固定约 3 分钟重启。
2. 按 Missing sensor 字段定位部件。
3. 优先更换已知良品外设总成测试。
4. 若外设更换无效，再检查板端座子、I2C/传感器总线与供电。
```

### smc_sensor_array

```text
【SMC PANIC / sensor array 方向】

命中字段：{matched_keywords}
适用重点：iPhone 13 及以上新机型更常见；需要结合机型和 sensor array 数值映射。

判断方式：
- sensor array 数值只能作为线索，不能单独作为最终结论。
- 需要结合近期维修史、固定重启时间、是否换过屏/尾插/电池/前感。

检测建议：{repair_steps_technical}
```

### dcp_display

```text
【DCP / 显示链路方向】

命中字段：{matched_keywords}
典型 panic：DCP PANIC、MIPIDSI、iomfb、AppleDCPSynopsysMIPIDSIController、Timing out on commit。

优先怀疑：屏幕总成、屏幕排线/座子、显示供电、MIPI DSI 通道。

检测建议：
1. 先问是否换过屏、摔过、进水。
2. 用已知良品屏幕 A/B 测试。
3. 检查屏幕座子、排线压伤、腐蚀。
4. 若良品屏仍复现，再查主板显示相关供电和 MIPI 线路。
```

### nand_ans

```text
【NAND / ANS / 存储方向】

命中字段：{matched_keywords}
常见表现：随机重启、刷机失败、卡白苹果、恢复错误、日志出现 ANS2 / NAND / NVMe / Unexpected link down。

风险级别：高。

建议：先备份数据；不要反复刷机；维修端优先判断 NAND、硬盘供电、焊点、主板层间或存储链路问题。
```

### baseband

```text
【基带 / 无服务方向】

命中字段：{matched_keywords}
常见表现：无服务、正在搜索、插卡触发重启、panic-base、AppleBaseband、CommCenter、刷机错误 -1。

建议：先确认 IMEI/基带固件是否正常显示；避免盲目刷机；维修端检查基带电源、射频、基带 CPU/PMU、板层和相关供电。
```

### wlan_pcie

```text
【Wi-Fi / 蓝牙 / PCIe 方向】

命中字段：{matched_keywords}
常见表现：Wi-Fi 灰色、蓝牙异常、随机重启、AppleBCMWLAN、PCIe port enable failed、link down。

建议：先确认 Wi-Fi/蓝牙功能是否可打开；维修端检查 WLAN/BT 模块、PCIe 通道、模块供电、焊接和进水腐蚀。
```

### aop_i2c

```text
【AOP / I2C / 外设总线方向】

命中字段：{matched_keywords}
常见表现：维修后重启、某外设失效、AOP PANIC、i2c bus stuck、checkBusStatus、timeout。

建议：优先隔离外设排线；按维修史从最近更换部件开始排查；必要时测量 I2C 上拉、电压和是否被外设拉低。
```

### power_thermal

```text
【电源 / 过温方向】

命中字段：{matched_keywords}
常见表现：发热、充电重启、开机电流异常、AppleSocHot、Hot Hot Hot、PMP NMI、PMU/PMIC。

建议：先停止重负载使用并备份；维修端检查短路、供电芯片、充电芯片、温度检测和主板局部发热。
```

### software_jetsam

```text
【软件 / 内存压力 / App 方向】

命中字段：{matched_keywords}
常见表现：App 闪退、卡顿、JetsamEvent、SpringBoard/watchdog，且没有明显硬件 panic。

建议：先清理存储、更新系统、卸载异常 App、观察是否复现；如果同时出现硬件 panic 字段，则不能按纯软件处理。
```


## 输出规则

- 必须展示置信度和证据等级。
- 单张截图、OCR 不完整、规则冲突时必须降权。
- 存储、基带、反复重启类问题必须提示先备份。
- 不得写“确定损坏”，应写“优先怀疑/高度怀疑/建议优先排查”。
- 报告结尾必须包含免责声明。