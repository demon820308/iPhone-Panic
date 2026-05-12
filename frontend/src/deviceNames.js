const DEVICE_NAME_MAP = {
  "iPhone5,3": "iPhone 5c",
  "iPhone5,4": "iPhone 5c",
  "iPhone8,1": "iPhone 6s",
  "iPhone8,2": "iPhone 6s Plus",
  "iPhone9,1": "iPhone 7",
  "iPhone9,2": "iPhone 7 Plus",
  "iPhone9,3": "iPhone 7",
  "iPhone9,4": "iPhone 7 Plus",
  "iPhone10,1": "iPhone 8",
  "iPhone10,2": "iPhone 8 Plus",
  "iPhone10,3": "iPhone X",
  "iPhone10,4": "iPhone 8",
  "iPhone10,5": "iPhone 8 Plus",
  "iPhone10,6": "iPhone X",
  "iPhone11,2": "iPhone XS",
  "iPhone11,4": "iPhone XS Max",
  "iPhone11,6": "iPhone XS Max",
  "iPhone11,8": "iPhone XR",
  "iPhone12,1": "iPhone 11",
  "iPhone12,3": "iPhone 11 Pro",
  "iPhone12,5": "iPhone 11 Pro Max",
  "iPhone12,8": "iPhone SE (2nd generation)",
  "iPhone13,1": "iPhone 12 mini",
  "iPhone13,2": "iPhone 12",
  "iPhone13,3": "iPhone 12 Pro",
  "iPhone13,4": "iPhone 12 Pro Max",
  "iPhone14,2": "iPhone 13 Pro",
  "iPhone14,3": "iPhone 13 Pro Max",
  "iPhone14,4": "iPhone 13 mini",
  "iPhone14,5": "iPhone 13",
  "iPhone14,6": "iPhone SE (3rd generation)",
  "iPhone15,2": "iPhone 14 Pro",
  "iPhone15,3": "iPhone 14 Pro Max",
  "iPhone15,4": "iPhone 14",
  "iPhone15,5": "iPhone 14 Plus",
  "iPhone16,1": "iPhone 15",
  "iPhone16,2": "iPhone 15 Plus",
  "iPhone16,3": "iPhone 15 Pro",
  "iPhone16,4": "iPhone 15 Pro Max",
  "iPhone17,1": "iPhone 16 Pro",
  "iPhone17,2": "iPhone 16 Pro Max",
  "iPhone17,3": "iPhone 16",
  "iPhone17,4": "iPhone 16 Plus",
  "iPhone17,5": "iPhone 16e / SE platform reference",
  "iPhone17,x": "iPhone 16 series",
  "iPhone18,1": "iPhone 17",
  "iPhone18,2": "iPhone 17 Air",
  "iPhone18,3": "iPhone 17 Pro",
  "iPhone18,4": "iPhone 17 Pro Max",
  "iPhone18,x": "iPhone 17 series",
};

const RAW_IDENTIFIER_RE = /^[A-Za-z]+\d+,(?:\d+|x)(?:\/[A-Za-z]*\d+,(?:\d+|x))*$/i;
const DEVICE_FAMILY_MAP = {
  iPhone18: "iPhone 17 series",
  iPhone17: "iPhone 16 series",
  iPhone16: "iPhone 15 series",
  iPhone15: "iPhone 14 series",
  iPhone14: "iPhone 13 series / iPhone SE (3rd generation)",
  iPhone13: "iPhone 12 series",
  iPhone12: "iPhone 11 series / iPhone SE (2nd generation)",
  iPhone11: "iPhone XS / XR series",
  iPhone10: "iPhone X / 8 series",
  iPhone9: "iPhone 7 series",
  iPhone8: "iPhone 6s series",
};

export function formatDeviceModel(value, { includeRaw = false } = {}) {
  const text = String(value || "").trim();
  if (!text || !RAW_IDENTIFIER_RE.test(text)) return text;

  const identifiers = text.split("/").map((item) => item.trim()).filter(Boolean);
  if (!identifiers.length) return text;

  const names = [...new Set(identifiers.map((identifier) => resolveIdentifierName(identifier)))];
  const displayName = names.length === 1 ? names[0] : names.join(" / ");
  if (includeRaw && displayName !== text) {
    return `${displayName} (${text})`;
  }
  return displayName;
}

function resolveIdentifierName(identifier) {
  if (DEVICE_NAME_MAP[identifier]) return DEVICE_NAME_MAP[identifier];

  const familyMatch = identifier.match(/^([A-Za-z]+\d+),/);
  if (familyMatch && DEVICE_FAMILY_MAP[familyMatch[1]]) {
    return DEVICE_FAMILY_MAP[familyMatch[1]];
  }

  const wildcardMatch = identifier.match(/^([A-Za-z]+\d+),x$/i);
  if (wildcardMatch && DEVICE_FAMILY_MAP[wildcardMatch[1]]) {
    return DEVICE_FAMILY_MAP[wildcardMatch[1]];
  }

  return identifier;
}
