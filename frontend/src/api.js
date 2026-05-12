import { clearAuthToken, getAuthToken } from "./storage.js";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";
const USER_TOKEN_KEY = "iphone-panic-user-token";

export function getUserToken() {
  let token = localStorage.getItem(USER_TOKEN_KEY);
  if (!token) {
    token = `web-${crypto.randomUUID()}`;
    localStorage.setItem(USER_TOKEN_KEY, token);
  }
  return token;
}

async function request(path, options = {}) {
  const headers = new Headers(options.headers || {});
  const authToken = getAuthToken();
  if (authToken) {
    headers.set("Authorization", `Bearer ${authToken}`);
  }
  headers.set("X-User-Token", getUserToken());
  if (options.body && !(options.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    const code = payload?.error?.code || "API_ERROR";
    if (code === "AUTH_REQUIRED" || response.status === 401) {
      clearAuthToken();
    }
    const friendly = code === "PAYMENT_REQUIRED"
      ? "完整报告尚未解锁，VIP 会员可直接查看，无需额外付费。"
      : code === "USAGE_LIMIT_EXCEEDED"
        ? payload?.error?.message || "今日免费诊断次数已用完，请先登录或升级会员。"
        : code === "AUTH_REQUIRED"
          ? "请先登录。"
          : "服务暂时未返回可用结果，请确认后端已启动后再试。";
    const error = new Error(friendly);
    error.code = code;
    error.status = response.status;
    throw error;
  }
  return payload;
}

export function diagnoseText(rawText, deviceModel, iosVersion) {
  return request("/api/v1/diagnose", {
    method: "POST",
    body: JSON.stringify({ raw_text: rawText, device_model: deviceModel, ios_version: iosVersion }),
  });
}

export function diagnoseImage(file) {
  const form = new FormData();
  form.append("image", file);
  return request("/api/v1/diagnose/image", { method: "POST", body: form });
}

export function startImageDiagnosisJob(file) {
  const form = new FormData();
  form.append("image", file);
  return request("/api/v1/diagnose/image/jobs", { method: "POST", body: form });
}

export function getImageDiagnosisJob(jobId) {
  return request(`/api/v1/diagnose/image/jobs/${jobId}`);
}

export function diagnoseFile(file) {
  const form = new FormData();
  form.append("file", file);
  return request("/api/v1/diagnose/file", { method: "POST", body: form });
}

export function submitQuestionnaire(id, answers) {
  return request(`/api/v1/diagnose/${id}/questionnaire`, {
    method: "POST",
    body: JSON.stringify({ answers }),
  });
}

export function getHistory(query = "") {
  const params = new URLSearchParams({ limit: "50" });
  if (query) {
    params.set("device_model", query);
  }
  return request(`/api/v1/history?${params.toString()}`);
}

export function getFullReport(id) {
  return request(`/api/v1/report/${id}/full`);
}

export function getTechReport(id) {
  return request(`/api/v1/report/${id}/tech`);
}

export function submitFeedback(id, data) {
  return request(`/api/v1/report/${id}/feedback`, {
    method: "POST",
    body: JSON.stringify(data),
  });
}

export function sendVerifyCode(phone) {
  return request("/api/v1/auth/send-code", {
    method: "POST",
    body: JSON.stringify({ phone }),
  });
}

export function loginWithCode(phone, code) {
  return request("/api/v1/auth/login", {
    method: "POST",
    body: JSON.stringify({ phone, code }),
  });
}

export function logoutUser() {
  return request("/api/v1/auth/logout", { method: "POST" });
}

export function getMe() {
  return request("/api/v1/auth/me");
}

export function updateProfile(data) {
  return request("/api/v1/auth/me", {
    method: "PUT",
    body: JSON.stringify(data),
  });
}

function buildQuery(params = {}) {
  const query = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value === undefined || value === null || value === "") return;
    query.set(key, String(value));
  });
  return query.toString();
}

export function getAdminDashboard() {
  return request("/api/v1/admin/dashboard");
}

export function getAdminUsers(params = {}) {
  const query = buildQuery(params);
  return request(`/api/v1/admin/users${query ? `?${query}` : ""}`);
}

export function updateAdminUser(id, data) {
  return request(`/api/v1/admin/users/${id}`, {
    method: "PUT",
    body: JSON.stringify(data),
  });
}

export function disableAdminUser(id) {
  return request(`/api/v1/admin/users/${id}`, {
    method: "DELETE",
  });
}

export function getAdminSettings() {
  return request("/api/v1/admin/settings");
}

export function updateAdminSettings(data) {
  return request("/api/v1/admin/settings", {
    method: "PUT",
    body: JSON.stringify(data),
  });
}

export function testAdminLLM() {
  return request("/api/v1/admin/settings/test-llm", {
    method: "POST",
  });
}

export function getAdminDiagnoses(params = {}) {
  const query = buildQuery(params);
  return request(`/api/v1/admin/diagnoses${query ? `?${query}` : ""}`);
}

export function getAdminRules(params = {}) {
  const query = buildQuery(params);
  return request(`/api/v1/admin/rules${query ? `?${query}` : ""}`);
}

export function updateAdminRule(ruleId, data) {
  return request(`/api/v1/admin/rules/${ruleId}`, {
    method: "PUT",
    body: JSON.stringify(data),
  });
}
