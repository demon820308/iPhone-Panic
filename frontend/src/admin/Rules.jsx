import React, { useEffect, useMemo, useState } from "react";
import { getAdminRules, updateAdminRule } from "../api.js";

export default function Rules() {
  const [items, setItems] = useState([]);
  const [keyword, setKeyword] = useState("");
  const [category, setCategory] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [expanded, setExpanded] = useState(null);

  useEffect(() => {
    setLoading(true);
    getAdminRules({ keyword: keyword || undefined, category: category || undefined })
      .then((data) => {
        setItems(data.items || []);
        setError("");
      })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [keyword, category]);

  const categories = useMemo(() => [...new Set(items.map((item) => item.category).filter(Boolean))], [items]);

  async function handleToggle(rule) {
    const nextStatus = rule.status === "Active" ? "Inactive" : "Active";
    try {
      const updated = await updateAdminRule(rule.rule_id, { status: nextStatus });
      setItems((current) => current.map((item) => (item.rule_id === updated.rule_id ? updated : item)));
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <section className="admin-section">
      <div className="admin-toolbar">
        <div className="admin-filters" style={{ flex: "1 1 760px" }}>
          <input
            className="admin-input"
            placeholder="搜索规则 ID / 名称 / 关键字"
            value={keyword}
            onChange={(event) => setKeyword(event.target.value)}
          />
          <select className="admin-select" value={category} onChange={(event) => setCategory(event.target.value)}>
            <option value="">全部分类</option>
            {categories.map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </select>
        </div>
        <div className="admin-meta">共 {items.length} 条规则</div>
      </div>

      {error ? <div className="admin-card">{error}</div> : null}
      {loading ? <div className="admin-loading">正在加载规则...</div> : null}

      {!loading && !items.length ? <div className="admin-card admin-empty">没有匹配的规则</div> : null}

      {!loading && items.length ? (
        <div className="admin-table-wrap">
          <table className="admin-table">
            <thead>
              <tr>
                <th>Rule ID</th>
                <th>Name</th>
                <th>Priority</th>
                <th>Category</th>
                <th>Status</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              {items.map((rule) => (
                <React.Fragment key={rule.rule_id}>
                  <tr>
                    <td>{rule.rule_id}</td>
                    <td>{rule.name}</td>
                    <td>{rule.priority || "-"}</td>
                    <td>{rule.category || "-"}</td>
                    <td>
                      <span className={`admin-badge ${rule.status === "Active" ? "active" : "inactive"}`}>
                        {rule.status}
                      </span>
                    </td>
                    <td>
                      <div className="admin-row-actions">
                        <button className={`admin-switch ${rule.status === "Active" ? "on" : ""}`} onClick={() => handleToggle(rule)} type="button">
                          <input checked={rule.status === "Active"} readOnly type="checkbox" />
                        </button>
                        <button className="admin-button ghost" onClick={() => setExpanded(expanded === rule.rule_id ? null : rule.rule_id)} type="button">
                          详情
                        </button>
                      </div>
                    </td>
                  </tr>
                  {expanded === rule.rule_id ? (
                    <tr className="admin-detail-row">
                      <td colSpan={6}>
                        <div className="admin-detail">
                          <div><strong>Primary suspect</strong><pre>{rule.primary_suspect || "-"}</pre></div>
                          <div><strong>Keywords</strong><pre>{(rule.keywords || []).join(", ") || "-"}</pre></div>
                        </div>
                      </td>
                    </tr>
                  ) : null}
                </React.Fragment>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
    </section>
  );
}
