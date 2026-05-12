import React, { useEffect, useMemo, useState } from "react";
import { getAdminDiagnoses } from "../api.js";

const PAGE_SIZE = 20;

export default function Diagnoses() {
  const [items, setItems] = useState([]);
  const [total, setTotal] = useState(0);
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [category, setCategory] = useState("");
  const [aiOnly, setAiOnly] = useState(false);
  const [offset, setOffset] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [expanded, setExpanded] = useState(null);

  useEffect(() => {
    setLoading(true);
    getAdminDiagnoses({
      date_from: dateFrom || undefined,
      date_to: dateTo || undefined,
      category: category || undefined,
      ai_only: aiOnly || undefined,
      limit: PAGE_SIZE,
      offset,
    })
      .then((data) => {
        setItems(data.items || []);
        setTotal(data.total || 0);
        setError("");
      })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [dateFrom, dateTo, category, aiOnly, offset]);

  const categories = useMemo(() => [...new Set(items.map((item) => item.category).filter(Boolean))], [items]);

  return (
    <section className="admin-section">
      <div className="admin-toolbar">
        <div className="admin-filters" style={{ flex: "1 1 860px" }}>
          <input
            className="admin-input"
            type="date"
            value={dateFrom}
            onChange={(event) => {
              setDateFrom(event.target.value);
              setOffset(0);
            }}
          />
          <input
            className="admin-input"
            type="date"
            value={dateTo}
            onChange={(event) => {
              setDateTo(event.target.value);
              setOffset(0);
            }}
          />
          <select
            className="admin-select"
            value={category}
            onChange={(event) => {
              setCategory(event.target.value);
              setOffset(0);
            }}
          >
            <option value="">全部分类</option>
            {categories.map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </select>
          <label className="admin-row-actions">
            <input
              checked={aiOnly}
              onChange={(event) => {
                setAiOnly(event.target.checked);
                setOffset(0);
              }}
              type="checkbox"
            />
            仅 AI 调用
          </label>
        </div>
        <div className="admin-meta">共 {total} 条记录</div>
      </div>

      {error ? <div className="admin-card">{error}</div> : null}
      {loading ? <div className="admin-loading">正在加载诊断记录...</div> : null}

      {!loading && !items.length ? <div className="admin-card admin-empty">没有符合条件的记录</div> : null}

      {!loading && items.length ? (
        <>
          <div className="admin-table-wrap">
            <table className="admin-table">
              <thead>
                <tr>
                  <th>时间</th>
                  <th>手机号</th>
                  <th>设备</th>
                  <th>分类</th>
                  <th>置信度</th>
                  <th>AI</th>
                  <th>付费</th>
                </tr>
              </thead>
              <tbody>
                {items.map((item) => (
                  <React.Fragment key={item.id}>
                    <tr onClick={() => setExpanded(expanded === item.id ? null : item.id)} style={{ cursor: "pointer" }}>
                      <td>{formatDate(item.created_at)}</td>
                      <td>{item.user_phone || "-"}</td>
                      <td>{item.device_model || "-"}</td>
                      <td>{item.category || "-"}</td>
                      <td>{item.confidence_score ?? "-"}</td>
                      <td>{item.ai_fallback_used || item.ai_report_used ? "是" : "否"}</td>
                      <td>{item.is_paid ? "是" : "否"}</td>
                    </tr>
                    {expanded === item.id ? (
                      <tr className="admin-detail-row">
                        <td colSpan={7}>
                          <div className="admin-detail">
                            <div>
                              <strong>原始日志</strong>
                              <pre>{item.raw_input || "-"}</pre>
                            </div>
                            <div>
                              <strong>匹配规则</strong>
                              <pre>{(item.matched_rules || []).join(", ") || "-"}</pre>
                            </div>
                            <div>
                              <strong>免费报告</strong>
                              <pre>{item.report_free || "-"}</pre>
                            </div>
                            <div>
                              <strong>完整报告</strong>
                              <pre>{item.report_full || "-"}</pre>
                            </div>
                          </div>
                        </td>
                      </tr>
                    ) : null}
                  </React.Fragment>
                ))}
              </tbody>
            </table>
          </div>

          <div className="admin-toolbar">
            <div className="admin-meta">
              第 {offset / PAGE_SIZE + 1} 页 / 共 {Math.max(1, Math.ceil(total / PAGE_SIZE))} 页
            </div>
            <div className="admin-row-actions">
              <button className="admin-button ghost" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))} type="button">
                上一页
              </button>
              <button
                className="admin-button ghost"
                disabled={offset + PAGE_SIZE >= total}
                onClick={() => setOffset(offset + PAGE_SIZE)}
                type="button"
              >
                下一页
              </button>
            </div>
          </div>
        </>
      ) : null}
    </section>
  );
}

function formatDate(value) {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString();
}
