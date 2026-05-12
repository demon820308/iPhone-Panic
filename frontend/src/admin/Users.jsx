import React, { useEffect, useMemo, useState } from "react";
import { disableAdminUser, getAdminUsers, updateAdminUser } from "../api.js";

const ROLE_OPTIONS = [
  { label: "全部角色", value: "" },
  { label: "普通用户", value: "user" },
  { label: "VIP", value: "vip" },
  { label: "管理员", value: "admin" },
  { label: "禁用", value: "disabled" },
];

export default function Users() {
  const [items, setItems] = useState([]);
  const [total, setTotal] = useState(0);
  const [phone, setPhone] = useState("");
  const [role, setRole] = useState("");
  const [offset, setOffset] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [editing, setEditing] = useState(null);

  useEffect(() => {
    setLoading(true);
    getAdminUsers({ phone: phone.trim() || undefined, role: role || undefined, limit: 20, offset })
      .then((data) => {
        setItems(data.items || []);
        setTotal(data.total || 0);
        setError("");
      })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [phone, role, offset]);

  const pages = useMemo(() => Math.max(1, Math.ceil(total / 20)), [total]);

  async function handleSave(payload) {
    if (!editing) return;
    const response = await updateAdminUser(editing.id, payload);
    setItems((current) => current.map((item) => (item.id === response.id ? response : item)));
    setEditing(null);
  }

  async function handleDisable(user) {
    if (!window.confirm(`确认禁用 ${user.phone} 吗？`)) return;
    try {
      const response = await disableAdminUser(user.id);
      setItems((current) => current.map((item) => (item.id === response.id ? response : item)));
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <section className="admin-section">
      <div className="admin-toolbar">
        <div className="admin-filters" style={{ flex: "1 1 720px" }}>
          <input
            className="admin-input"
            placeholder="搜索手机号"
            value={phone}
            onChange={(event) => {
              setPhone(event.target.value);
              setOffset(0);
            }}
          />
          <select
            className="admin-select"
            value={role}
            onChange={(event) => {
              setRole(event.target.value);
              setOffset(0);
            }}
          >
            {ROLE_OPTIONS.map((item) => (
              <option key={item.value || "all"} value={item.value}>
                {item.label}
              </option>
            ))}
          </select>
        </div>
        <div className="admin-meta">共 {total} 位用户</div>
      </div>

      {error ? <div className="admin-card">{error}</div> : null}
      {loading ? <div className="admin-loading">正在加载用户...</div> : null}

      {!loading && !items.length ? (
        <div className="admin-card admin-empty">没有匹配的用户</div>
      ) : null}

      {!loading && items.length ? (
        <>
          <div className="admin-table-wrap">
            <table className="admin-table">
              <thead>
                <tr>
                  <th>手机号</th>
                  <th>角色</th>
                  <th>注册时间</th>
                  <th>VIP 到期</th>
                  <th>诊断数</th>
                  <th>操作</th>
                </tr>
              </thead>
              <tbody>
                {items.map((user) => (
                  <tr key={user.id}>
                    <td>{user.phone}</td>
                    <td>
                      <span className={`admin-badge ${user.role}`}>{user.role}</span>
                    </td>
                    <td>{formatDate(user.created_at)}</td>
                    <td>{formatDate(user.vip_expires_at) || "-"}</td>
                    <td>{user.diagnosis_count}</td>
                    <td>
                      <div className="admin-row-actions">
                        <button className="admin-button ghost" onClick={() => setEditing(user)} type="button">
                          修改
                        </button>
                        <button className="admin-button critical" onClick={() => handleDisable(user)} type="button">
                          禁用
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="admin-toolbar">
            <div className="admin-meta">
              第 {offset / 20 + 1} / {pages} 页
            </div>
            <div className="admin-row-actions">
              <button
                className="admin-button ghost"
                disabled={offset === 0}
                onClick={() => setOffset(Math.max(0, offset - 20))}
                type="button"
              >
                上一页
              </button>
              <button
                className="admin-button ghost"
                disabled={offset + 20 >= total}
                onClick={() => setOffset(offset + 20)}
                type="button"
              >
                下一页
              </button>
            </div>
          </div>
        </>
      ) : null}

      {editing ? (
        <EditUserModal
          user={editing}
          onClose={() => setEditing(null)}
          onSave={handleSave}
        />
      ) : null}
    </section>
  );
}

function EditUserModal({ user, onClose, onSave }) {
  const [role, setRole] = useState(user.role);
  const [vipExpiresAt, setVipExpiresAt] = useState(toDateInput(user.vip_expires_at));
  const [error, setError] = useState("");
  const requiresVipDate = role === "vip";

  async function submit(event) {
    event.preventDefault();
    setError("");
    try {
      await onSave({
        role,
        vip_expires_at: requiresVipDate ? ensureDateTime(vipExpiresAt) : null,
      });
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="admin-modal-backdrop">
      <form className="admin-modal" onSubmit={submit}>
        <h3>修改会员</h3>
        <div className="admin-meta">{user.phone}</div>
        <div className="admin-form-grid">
          <label className="full">
            <div className="admin-meta">角色</div>
            <select className="admin-select" value={role} onChange={(event) => setRole(event.target.value)}>
              {ROLE_OPTIONS.slice(1).map((item) => (
                <option key={item.value} value={item.value}>
                  {item.label}
                </option>
              ))}
            </select>
          </label>
          <label className="full">
            <div className="admin-meta">VIP 到期时间</div>
            <input
              className="admin-input"
              disabled={!requiresVipDate}
              type="date"
              value={vipExpiresAt}
              onChange={(event) => setVipExpiresAt(event.target.value)}
            />
          </label>
        </div>
        {error ? <div className="admin-card">{error}</div> : null}
        <div className="admin-row-actions" style={{ justifyContent: "flex-end", marginTop: 16 }}>
          <button className="admin-button ghost" onClick={onClose} type="button">
            取消
          </button>
          <button className="admin-button" type="submit">
            保存
          </button>
        </div>
      </form>
    </div>
  );
}

function toDateInput(value) {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  return date.toISOString().slice(0, 10);
}

function ensureDateTime(value) {
  if (!value) return null;
  return `${value}T23:59:59+00:00`;
}

function formatDate(value) {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleString();
}
