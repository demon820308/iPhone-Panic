const DIAGNOSES_KEY = "iphone-panic-diagnoses";
const AUTH_TOKEN_KEY = "iphone-panic-auth-token";
const AUTH_USER_KEY = "iphone-panic-auth-user";
const GUEST_USAGE_KEY = "iphone-panic-guest-usage";

function sanitizeText(value) {
  if (typeof value !== "string") return value;
  return value
    .replace(/<think\b[^>]*>[\s\S]*?<\/think>/gi, "")
    .replace(/<analysis\b[^>]*>[\s\S]*?<\/analysis>/gi, "")
    .trim();
}

function sanitizeDiagnosis(diagnosis) {
  if (!diagnosis || typeof diagnosis !== "object") return diagnosis;
  return {
    ...diagnosis,
    free_report: sanitizeText(diagnosis.free_report),
    full_report: sanitizeText(diagnosis.full_report),
    tech_report: sanitizeText(diagnosis.tech_report),
    ocr_text: sanitizeText(diagnosis.ocr_text),
  };
}

export function saveDiagnosis(diagnosis) {
  const diagnoses = readDiagnoses();
  diagnoses[diagnosis.diagnosis_id] = sanitizeDiagnosis({
    ...diagnoses[diagnosis.diagnosis_id],
    ...diagnosis,
    updated_at: new Date().toISOString(),
  });
  sessionStorage.setItem(DIAGNOSES_KEY, JSON.stringify(diagnoses));
}

export function readDiagnosis(id) {
  const diagnosis = readDiagnoses()[id];
  return diagnosis ? sanitizeDiagnosis(diagnosis) : null;
}

function readDiagnoses() {
  try {
    return JSON.parse(sessionStorage.getItem(DIAGNOSES_KEY) || "{}");
  } catch {
    return {};
  }
}

// Auth token management

export function getAuthToken() {
  return localStorage.getItem(AUTH_TOKEN_KEY);
}

export function setAuthToken(token) {
  localStorage.setItem(AUTH_TOKEN_KEY, token);
}

export function clearAuthToken() {
  localStorage.removeItem(AUTH_TOKEN_KEY);
  localStorage.removeItem(AUTH_USER_KEY);
}

export function getSavedUser() {
  try {
    return JSON.parse(localStorage.getItem(AUTH_USER_KEY) || "null");
  } catch {
    return null;
  }
}

export function setSavedUser(user) {
  localStorage.setItem(AUTH_USER_KEY, JSON.stringify(user));
}

// Guest usage tracking (localStorage-based, for non-authenticated users)

export function getGuestUsage() {
  try {
    const data = JSON.parse(localStorage.getItem(GUEST_USAGE_KEY) || "{}");
    const today = new Date().toISOString().slice(0, 10);
    if (data.date !== today) {
      return { date: today, count: 0 };
    }
    return data;
  } catch {
    return { date: new Date().toISOString().slice(0, 10), count: 0 };
  }
}

export function incrementGuestUsage() {
  const usage = getGuestUsage();
  const updated = { date: usage.date, count: usage.count + 1 };
  localStorage.setItem(GUEST_USAGE_KEY, JSON.stringify(updated));
  return updated;
}

export function getGuestRemaining(limit = 3) {
  const usage = getGuestUsage();
  return Math.max(0, limit - usage.count);
}
