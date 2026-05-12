import React, { useEffect, useState } from "react";
import { getAdminSettings, testAdminLLM, updateAdminSettings } from "../api.js";

const PROVIDERS = [
  { value: "deepseek", label: "DeepSeek" },
  { value: "openai", label: "OpenAI" },
  { value: "qwen", label: "通义千问" },
  { value: "custom", label: "Custom" },
];

export default function LLMConfig() {
  const [settings, setSettings] = useState(null);
  const [apiKeyDraft, setApiKeyDraft] = useState("");
  const [showKey, setShowKey] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [testResult, setTestResult] = useState(null);

  useEffect(() => {
    getAdminSettings()
      .then((data) => {
        setSettings(data);
        setError("");
      })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return <div className="admin-loading">正在加载 LLM 配置...</div>;
  }

  if (!settings) {
    return <div className="admin-card">无法加载配置</div>;
  }

  function updateField(field, value) {
    setSettings((current) => ({ ...current, [field]: value }));
  }

  async function handleSave(event) {
    event.preventDefault();
    setSaving(true);
    setError("");
    setMessage("");
    try {
      const payload = {
        llm_enabled: settings.llm_enabled,
        llm_provider: settings.llm_provider,
        llm_model: settings.llm_model,
        llm_base_url: settings.llm_base_url,
      };
      if (apiKeyDraft.trim()) {
        payload.llm_api_key = apiKeyDraft.trim();
      }
      const next = await updateAdminSettings(payload);
      setSettings((current) => ({
        ...current,
        ...next,
      }));
      setApiKeyDraft("");
      setShowKey(false);
      setMessage("配置已保存");
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  async function handleTest() {
    setTesting(true);
    setTestResult(null);
    try {
      const result = await testAdminLLM();
      setTestResult(result);
    } catch (err) {
      setTestResult({ success: false, error: err.message });
    } finally {
      setTesting(false);
    }
  }

  const hasBaseUrl = settings.llm_provider === "custom";

  return (
    <form className="admin-section" onSubmit={handleSave}>
      {error ? <div className="admin-card">{error}</div> : null}
      {message ? <div className="admin-card">{message}</div> : null}

      <div className="admin-card admin-grid">
        <div className="admin-toggle-row">
          <div>
            <h3>启用 AI</h3>
            <div className="admin-meta">关闭后诊断流程将只使用规则引擎</div>
          </div>
          <button
            className={`admin-switch ${settings.llm_enabled ? "on" : ""}`}
            onClick={() => updateField("llm_enabled", !settings.llm_enabled)}
            type="button"
          >
            <input readOnly checked={settings.llm_enabled} type="checkbox" />
          </button>
        </div>

        <label>
          <div className="admin-meta">供应商</div>
          <select
            className="admin-select"
            value={settings.llm_provider}
            onChange={(event) => updateField("llm_provider", event.target.value)}
          >
            {PROVIDERS.map((item) => (
              <option key={item.value} value={item.value}>
                {item.label}
              </option>
            ))}
          </select>
        </label>

        <label>
          <div className="admin-meta">API Key</div>
          <div className="admin-row-actions">
            <input
              className="admin-input"
              placeholder={settings.api_key_masked || "未配置"}
              type={showKey ? "text" : "password"}
              value={apiKeyDraft}
              onChange={(event) => setApiKeyDraft(event.target.value)}
            />
            <button className="admin-button ghost" onClick={() => setShowKey((value) => !value)} type="button">
              {showKey ? "隐藏" : "显示"}
            </button>
          </div>
        </label>

        <label>
          <div className="admin-meta">模型名称</div>
          <input
            className="admin-input"
            value={settings.llm_model}
            onChange={(event) => updateField("llm_model", event.target.value)}
            placeholder="deepseek-chat"
          />
        </label>

        {hasBaseUrl ? (
          <label>
            <div className="admin-meta">Base URL</div>
            <input
              className="admin-input"
              value={settings.llm_base_url}
              onChange={(event) => updateField("llm_base_url", event.target.value)}
              placeholder="https://api.example.com/v1"
            />
          </label>
        ) : null}

        {!settings.api_key_masked ? (
          <div className="admin-card" style={{ margin: 0 }}>
            当前未配置 API Key，测试连接时会提示未配置。
          </div>
        ) : null}

        <div className="admin-row-actions">
          <button className="admin-button" disabled={saving} type="submit">
            {saving ? "保存中..." : "保存配置"}
          </button>
          <button className="admin-button ghost" disabled={testing} onClick={handleTest} type="button">
            {testing ? "测试中..." : "测试连接"}
          </button>
        </div>
      </div>

      {testResult ? (
        <div className={`admin-card ${testResult.success ? "active" : "inactive"}`}>
          {testResult.success
            ? `连接成功 · ${testResult.latency_ms}ms · ${testResult.response}`
            : `连接失败 · ${testResult.error}`}
        </div>
      ) : null}
    </form>
  );
}
