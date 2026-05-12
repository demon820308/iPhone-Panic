"""Generate gold_test_set.json from case library."""
import json
import os
import random
from collections import Counter

random.seed(42)

# ── Load all cases ──
files = [
    ('data/cases/iphone_xs_xr_se.json', 'iphone_xs_xr_se.json'),
    ('data/cases/iphone11_15.json', 'iphone11_15.json'),
    ('data/cases/iphone16_plus.json', 'iphone16_plus.json'),
    ('data/cases/iphone7_below.json', 'iphone7_below.json'),
    ('data/cases/iphone8_x.json', 'iphone8_x.json'),
]

all_cases = []
for fpath, src_name in files:
    with open(fpath, 'r', encoding='utf-8') as fh:
        data = json.load(fh)
    for case in data:
        case['_source_file'] = src_name
    all_cases.extend(data)

print(f"Total cases loaded: {len(all_cases)}")


# ── Helpers ──
def get_kw(c):
    return c.get('panic_keywords') or c.get('matched_keywords', '')


def get_model(c):
    return c.get('model') or c.get('device_model') or c.get('series', 'Unknown')


def get_product_id(c):
    return c.get('product_id', 'Unknown')


def get_diagnosis(c):
    return c.get('diagnosis_result', 'Unknown')


def get_root_cause(c):
    return c.get('root_cause', '')


def get_confidence_val(c):
    conf = c.get('confidence', '')
    if isinstance(conf, (int, float)):
        return int(conf * 100) if conf <= 1 else int(conf)
    conf = str(conf)
    if '高' in conf:
        return 85
    if '中高' in conf:
        return 78
    if '中' in conf:
        return 70
    if '低' in conf:
        return 55
    if '公开' in conf:
        return 75
    try:
        v = float(conf)
        return int(v * 100) if v <= 1 else int(v)
    except Exception:
        return 70


# ── Category classification ──
def classify(c):
    kw = get_kw(c)
    kw_lower = kw.lower()
    diag = get_diagnosis(c)
    src = c['_source_file']

    # iPhone 7 and below (special models)
    if src == 'iphone7_below.json':
        return 'special_models'

    # Thermalmonitord / Missing sensor
    if 'thermalmonitord' in kw_lower and 'missing sensor' in kw_lower:
        return 'thermal_sensor'
    if 'thermalmonitord' in kw_lower:
        return 'thermal_sensor'
    if 'missing sensor' in kw_lower:
        return 'thermal_sensor'

    # SMC PANIC / sensor array
    if 'smc panic' in kw_lower or 'smc bsc' in kw_lower or 'sensor array' in kw_lower:
        return 'smc_panic'

    # DCP / Display
    if any(k in kw for k in ['DCP', 'MIPIDSI', 'iomfb']):
        return 'display'
    if '显示' in diag or '屏幕' in diag or '背光' in diag:
        return 'display'

    # NAND / ANS / Storage
    if any(k in kw_lower for k in ['ans2', 'nand', 'unexpected link down', 'pci link up failed']):
        return 'nand_storage'

    # Baseband / No Service
    if any(k in kw_lower for k in ['baseband', 'modem', 'commcenter', 'no service', 'searching']):
        return 'baseband'

    # WiFi / BT / PCIe
    if any(k in kw for k in ['AppleBCMWLAN', 'WiFi', 'Wi-Fi', 'WLAN', 'Bluetooth', 'PCIePort', 'wifid']):
        return 'wifi_bt'
    if any(k in kw_lower for k in ['apcie', 'wlan pcie']):
        return 'wifi_bt'

    # AOP / I2C
    if any(k in kw for k in ['AOP', 'i2c', 'I2C', 'RTKit']):
        return 'aop_i2c'

    # Power / Over-temperature
    if any(k in kw for k in ['AppleSocHot', 'PMU', 'overheat', 'overtemp']):
        return 'power_thermal'
    if '过温' in diag or '电源' in diag or '短路' in diag or '供电' in diag:
        return 'power_thermal'
    if '电池' in diag and ('温度' in diag or '电压' in diag or 'PMU' in kw):
        return 'power_thermal'

    # Software / Jetsam
    if any(k in diag for k in ['软件', '系统看门狗', '看门狗']):
        return 'software'
    if 'watchdog timeout' in kw_lower and 'no successful checkins' in kw_lower:
        return 'software'

    # Insufficient info
    if '未给出完整' in kw or kw.strip() == 'panic-full':
        return 'insufficient'
    if '一次性' in diag or '观察' in diag or '不确定' in diag:
        return 'insufficient'

    # Multi-rule conflict: ambiguous platform errors, MTP PANIC (touch/sensor overlap),
    # SOCNI1 (platform interconnect), or cases where diagnosis itself is uncertain
    if 'mtp panic' in kw_lower or 'socni1' in kw_lower:
        return 'multi_conflict'
    if '复合' in diag or '组合' in diag:
        return 'multi_conflict'
    cat_hits = set()
    if 'thermalmonitord' in kw_lower or 'sensor' in kw_lower:
        cat_hits.add('thermal')
    if 'nand' in kw_lower or 'ans2' in kw_lower:
        cat_hits.add('nand')
    if 'baseband' in kw_lower or 'modem' in kw_lower:
        cat_hits.add('baseband')
    if 'wlan' in kw_lower or 'wifi' in kw_lower or 'bcm' in kw_lower:
        cat_hits.add('wifi')
    if 'i2c' in kw_lower or 'aop' in kw_lower:
        cat_hits.add('aop')
    if 'display' in kw_lower or 'mipi' in kw_lower or 'dcp' in kw_lower:
        cat_hits.add('display')
    if len(cat_hits) >= 2:
        return 'multi_conflict'

    # Battery data cases (AppleSmartBattery / gas gauge) → power_thermal
    if 'applesmartbattery' in kw_lower or 'gas gauge' in kw_lower or 'battery data' in kw_lower:
        return 'power_thermal'

    # Charging chain cases
    if '充电' in diag or 'tristar' in kw_lower or 'tigris' in kw_lower:
        return 'power_thermal'

    return 'other'


# ── Classify all ──
for c in all_cases:
    c['_category'] = classify(c)

cat_counts = Counter(c['_category'] for c in all_cases)
print("=== Category distribution ===")
for k, v in cat_counts.most_common():
    print(f"  {k}: {v}")


# ── Selection targets ──
targets = {
    'thermal_sensor': 10,
    'smc_panic': 8,
    'display': 8,
    'nand_storage': 8,
    'baseband': 8,
    'wifi_bt': 8,
    'aop_i2c': 5,
    'power_thermal': 5,
    'software': 5,
    'insufficient': 5,
    'multi_conflict': 5,
    'special_models': 5,
}


# ── Select cases ──
selected = []
used_ids = set()

for cat, count in targets.items():
    pool = [c for c in all_cases if c['_category'] == cat and c['case_id'] not in used_ids]

    if len(pool) < count:
        print(f"WARNING: {cat} has only {len(pool)} cases, need {count}")

    chosen = random.sample(pool, min(count, len(pool)))
    for c in chosen:
        used_ids.add(c['case_id'])
    selected.extend(chosen)

print(f"\nSelected: {len(selected)} cases")


# ── Expected fields mapping ──
cat_to_expected = {
    'thermal_sensor': {
        'expected_category': '传感器/热管理',
        'expected_log_type': 'panic-full',
        'expected_evidence_level': 'A',
        'expected_rule_id_pattern': 'V2-R0001~R0010',
    },
    'smc_panic': {
        'expected_category': 'SMC PANIC / sensor array',
        'expected_log_type': 'panic-full',
        'expected_evidence_level': 'A',
        'expected_rule_id_pattern': 'V2-R0011~R0020',
    },
    'display': {
        'expected_category': 'DCP/显示链路',
        'expected_log_type': 'panic-full',
        'expected_evidence_level': 'A',
        'expected_rule_id_pattern': 'V2-R0021~R0030',
    },
    'nand_storage': {
        'expected_category': 'NAND/ANS/存储',
        'expected_log_type': 'panic-full',
        'expected_evidence_level': 'A',
        'expected_rule_id_pattern': 'V2-R0031~R0040',
    },
    'baseband': {
        'expected_category': '基带/无服务',
        'expected_log_type': 'panic-full',
        'expected_evidence_level': 'B',
        'expected_rule_id_pattern': 'V2-R0041~R0050',
    },
    'wifi_bt': {
        'expected_category': 'Wi-Fi/蓝牙/PCIe',
        'expected_log_type': 'panic-full',
        'expected_evidence_level': 'B',
        'expected_rule_id_pattern': 'V2-R0051~R0060',
    },
    'aop_i2c': {
        'expected_category': 'AOP/I2C/外设总线',
        'expected_log_type': 'panic-full',
        'expected_evidence_level': 'B',
        'expected_rule_id_pattern': 'V2-R0061~R0070',
    },
    'power_thermal': {
        'expected_category': '电源/过温',
        'expected_log_type': 'panic-full',
        'expected_evidence_level': 'B',
        'expected_rule_id_pattern': 'V2-R0071~R0080',
    },
    'software': {
        'expected_category': '软件/Jetsam',
        'expected_log_type': 'panic-full',
        'expected_evidence_level': 'C',
        'expected_rule_id_pattern': 'V2-R0081~R0090',
    },
    'insufficient': {
        'expected_category': '信息不足/误识别',
        'expected_log_type': 'panic-full',
        'expected_evidence_level': 'D',
        'expected_rule_id_pattern': 'V2-R0091~R0100',
    },
    'multi_conflict': {
        'expected_category': '多规则冲突',
        'expected_log_type': 'panic-full',
        'expected_evidence_level': 'B',
        'expected_rule_id_pattern': 'V2-R0101~R0110',
    },
    'special_models': {
        'expected_category': '特殊机型（iPhone 7及以下）',
        'expected_log_type': 'panic-full',
        'expected_evidence_level': 'B',
        'expected_rule_id_pattern': 'V2-R0111~R0120',
    },
}

# Keyword extraction lists
keyword_lists = {
    'thermal_sensor': ['thermalmonitord', 'Missing sensor(s)', 'PRS0', 'Prs0', 'mic1', 'mic2', 'TG0B', 'TG0V', 'TG0P'],
    'smc_panic': ['SMC PANIC', 'SMC BSC failure', 'sensor array', '0xa1', '0x80000', '0x100000', '0x500000'],
    'display': ['DCP PANIC', 'MIPIDSI', 'AppleDCPSynopsysMIPIDSIController', 'iomfb', 'backlight'],
    'nand_storage': ['ANS2 Recoverable Panic', 'NAND', 'PCI link up failed', 'Unexpected link down', 'iBoot panic'],
    'baseband': ['baseband', 'AppleBaseband', 'CommCenter', 'modem', 'signal drops', 'No Service'],
    'wifi_bt': ['AppleBCMWLAN', 'WiFi', 'WLAN', 'Bluetooth', 'PCIePort', 'port enable failed', 'completion timeout'],
    'aop_i2c': ['AOP PANIC', 'AOP NMI', 'i2c', 'I2C', 'RTKit', 'PREFETCH ABORT', 'Bosch'],
    'display': ['DCP PANIC', 'MIPIDSI', 'AppleDCPSynopsysMIPIDSIController', 'iomfb', 'backlight', 'AppleM2ScalerCSCDriver', 'setPowerState', 'IOServicePM'],
    'power_thermal': ['AppleSocHot', 'PMU', 'thermal', 'overheat', 'battery', 'AppleSmartBattery', 'gas gauge', 'Tristar', 'Tigris'],
    'software': ['watchdog timeout', 'no successful checkins', 'SpringBoard', 'backboardd', 'JetsamEvent'],
    'multi_conflict': ['MTP PANIC', 'SOCNI1', 'ubsan', 'MBOX_TL_HID', 'RXCU_NOACCESS', 'AppleH17P', 'composite'],
    'insufficient': ['panic-full', '一次性', '观察'],
}


def extract_keywords(c, cat):
    kw = get_kw(c)
    found = []
    if cat in keyword_lists:
        for sk in keyword_lists[cat]:
            if sk.lower() in kw.lower():
                found.append(sk)
    if not found:
        parts = [p.strip() for p in kw.split(';') if p.strip()]
        found = parts[:3]
    return found


def construct_input_text(c, cat):
    kw = get_kw(c)
    model = get_model(c)
    pid = get_product_id(c)

    lines = []
    lines.append('panic(cpu 0 caller 0xffffff801e8a4578):')

    if cat == 'thermal_sensor':
        sensor = 'PRS0'
        for s in ['PRS0', 'Prs0', 'mic1', 'mic2', 'TG0B', 'TG0V', 'TG0P']:
            if s in kw:
                sensor = s
                break
        lines.append(f'"thermalmonitord" - Loss of or failure to reach service: com.apple.iokit.IOHIDEvent.service (Missing sensor(s): {sensor})')
    elif cat == 'smc_panic':
        code = '0xa1'
        for part in kw.split(';'):
            part = part.strip()
            if part.startswith('0x'):
                code = part
                break
        lines.append(f'"SMC PANIC" - ASSERT ... SMC BSC failure ({code})')
    elif cat == 'display':
        if 'scaler' in kw.lower() or 'm2scaler' in kw.lower():
            lines.append('"DCP PANIC" - AppleM2ScalerCSCDriver::setPowerState(...) timed out after 10210 ms @IOServicePM.cpp')
        else:
            lines.append('"DCP PANIC" - AppleDCPSynopsysMIPIDSIController::timeout iomfb_mailbox')
    elif cat == 'nand_storage':
        lines.append('"ANS2 Recoverable Panic" - PCI link up failed; Unexpected link down')
    elif cat == 'baseband':
        lines.append('"baseband" - CommCenter: signal drops; no successful checkins')
    elif cat == 'wifi_bt':
        lines.append('"AppleBCMWLAN" - PCIePort: port enable failed; completion timeout')
    elif cat == 'aop_i2c':
        lines.append('"AOP PANIC" - AOP NMI; PREFETCH ABORT; i2c error')
    elif cat == 'power_thermal':
        if 'smartbattery' in kw.lower() or 'gas gauge' in kw.lower():
            lines.append('"panic-full" - battery data missing; 0% battery; gas gauge; AppleSmartBattery')
        elif 'tristar' in kw.lower() or 'tigris' in kw.lower():
            lines.append('"Tristar" - no charge; 0mA; charging IC failure')
        else:
            lines.append('"AppleSocHot" - thermal shutdown; over-temperature protection')
    elif cat == 'software':
        lines.append('"userspace watchdog timeout" - no successful checkins from service: backboardd')
    elif cat == 'insufficient':
        lines.append('"panic-full" - [insufficient panicString data]')
    elif cat == 'multi_conflict':
        if 'mtp' in kw.lower():
            lines.append('"MTP PANIC" - ubsan: implicit-conversion - MBOX_TL_HID; touch/sensor subsystem conflict')
        elif 'socni1' in kw.lower():
            lines.append('"SOCNI1" - RXCU_NOACCESS_ERR_NS0 @AppleH17PPlatformErrorHandler.cpp; platform interconnect error')
        elif '复合' in get_diagnosis(c):
            lines.append('"panic" - Multiple hardware subsystem failures detected; composite board fault')
        else:
            lines.append('"panic" - Multiple subsystem failures detected; ambiguous root cause')
    elif cat == 'special_models':
        if 'Audio' in kw:
            lines.append('"Audio IC" - boot loop; audio codec failure; C12 pad weak trace')
        elif 'Touch' in kw:
            lines.append('"Touch Disease" - touch IC failure; board flex damage')
        elif 'baseband' in kw.lower():
            lines.append('"Baseband" - No Service; baseband error -1')
        elif 'Tristar' in kw or 'Tigris' in kw:
            lines.append('"Tristar" - no charge; 0mA; boot loop')
        else:
            lines.append(f'"panic" - {kw[:80]}')
    else:
        lines.append(f'"unknown" - {kw[:80]}')

    lines.append(f'Product: {pid}')
    lines.append(f'Model: {model}')
    lines.append('OS Version: iPhone OS 17.4 (21E219)')
    lines.append('Kernel Version: Darwin Kernel Version 23.4.0')

    return '\n'.join(lines)


def get_expected_primary_suspect(c, cat):
    rc = get_root_cause(c)
    suspects = {
        'thermal_sensor': '尾插/充电口排线',
        'smc_panic': '电池/电池座排线',
        'display': '屏幕排线/显示模组',
        'nand_storage': 'NAND芯片/主板层',
        'baseband': '基带芯片/射频供电',
        'wifi_bt': 'Wi-Fi模组/PCIe链路',
        'aop_i2c': '传感器总线/外设排线',
        'power_thermal': '电池/PMU/供电电路',
        'software': '系统服务/固件',
        'insufficient': '无法确定',
        'multi_conflict': '需进一步分段排查',
        'special_models': 'Audio IC/基带芯片',
    }
    if rc and len(rc) > 5:
        return rc[:40]
    return suspects.get(cat, '未知')


# ── Generate entries ──
gold = []
test_id_counter = 1

for c in selected:
    cat = c['_category']
    exp = cat_to_expected[cat]
    kw_list = extract_keywords(c, cat)
    conf = get_confidence_val(c)

    entry = {
        'test_id': f'GT-{test_id_counter:03d}',
        'source_case_id': c['case_id'],
        'source_file': c['_source_file'],
        'input_text': construct_input_text(c, cat),
        'expected_log_type': exp['expected_log_type'],
        'expected_category': exp['expected_category'],
        'expected_primary_suspect': get_expected_primary_suspect(c, cat),
        'expected_rule_id_pattern': exp['expected_rule_id_pattern'],
        'expected_confidence_min': max(50, conf - 15),
        'expected_confidence_max': min(95, conf + 10),
        'expected_evidence_level': exp['expected_evidence_level'],
        'expected_keywords': kw_list,
        'notes': f'{get_model(c)} - {get_diagnosis(c)[:30]}',
    }
    gold.append(entry)
    test_id_counter += 1

# ── Verify coverage ──
cat_counter = Counter(e['expected_category'] for e in gold)
print("\n=== Final category coverage ===")
for cat, count in sorted(cat_counter.items(), key=lambda x: -x[1]):
    print(f"  {cat}: {count}")

print(f"\nTotal entries: {len(gold)}")

# ── Write output ──
os.makedirs('tests', exist_ok=True)
with open('tests/gold_test_set.json', 'w', encoding='utf-8') as f:
    json.dump(gold, f, ensure_ascii=False, indent=2)

print("Wrote tests/gold_test_set.json")

# ── Validate ──
with open('tests/gold_test_set.json', 'r', encoding='utf-8') as f:
    validated = json.load(f)
print(f"Validated: {len(validated)} entries, JSON is valid")

# ── Spot check ──
print("\n=== Sample entries ===")
for e in validated[:3]:
    print(f"\n{e['test_id']}: {e['expected_category']}")
    print(f"  source: {e['source_case_id']} ({e['source_file']})")
    print(f"  keywords: {e['expected_keywords']}")
    print(f"  confidence: {e['expected_confidence_min']}-{e['expected_confidence_max']}")
    print(f"  evidence: {e['expected_evidence_level']}")
