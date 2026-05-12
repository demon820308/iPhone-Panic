import React, { useEffect, useMemo, useState } from "react";
import { getAdminDashboard } from "../api.js";

export default function Dashboard() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    getAdminDashboard()
      .then(setData)
      .catch((err) => setError(err.message));
  }, []);

  const trend = data?.trend || [];
  const categories = data?.categories || [];
  const topRules = data?.top_rules || [];

  const pieStyle = useMemo(() => buildPieStyle(categories), [categories]);
  const linePoints = useMemo(() => buildLinePoints(trend), [trend]);

  if (error) {
    return <div className="admin-card">{error}</div>;
  }

  if (!data) {
    return <div className="admin-loading">正在加载 Dashboard...</div>;
  }

  return (
    <div className="admin-grid">
      {data.warnings?.length ? (
        <div className="admin-card">
          <h3>数据警告</h3>
          <div className="admin-meta">{data.warnings.join(" · ")}</div>
        </div>
      ) : null}

      <section className="admin-stats">
        <StatCard label="今日诊断数" value={data.today_diagnoses} hint="今日新增诊断" />
        <StatCard label="总诊断数" value={data.total_diagnoses} hint="全部诊断记录" />
        <StatCard label="用户数" value={data.total_users} hint={`VIP ${data.conversion.vip_users} 人`} />
        <StatCard label="VIP 数" value={data.vip_users} hint={`转化率 ${data.conversion.rate}%`} />
      </section>

      <section className="admin-panels">
        <article className="admin-card admin-chart">
          <div className="admin-chart-head">
            <div>
              <h3>7 日趋势图</h3>
              <span>基于诊断记录创建时间</span>
            </div>
            <span>今日 AI 调用 {data.today_ai_calls}</span>
          </div>
          <div className="admin-line-chart">
            <svg viewBox="0 0 720 180" preserveAspectRatio="none" role="img" aria-label="七日趋势">
              {Array.from({ length: 5 }, (_, index) => {
                const y = 20 + index * 35;
                return <line className="grid-line" key={index} x1="0" x2="720" y1={y} y2={y} />;
              })}
              <polyline className="line" points={linePoints} />
              {trend.map((point, index) => {
                const { x, y } = linePointPosition(trend, index);
                return <circle className="dot" cx={x} cy={y} key={point.date} r="4.5" />;
              })}
            </svg>
          </div>
          <div className="admin-meta">
            {trend.map((point) => `${point.date}: ${point.count}`).join(" · ")}
          </div>
        </article>

        <article className="admin-card admin-chart">
          <div className="admin-chart-head">
            <div>
              <h3>故障分类饼图</h3>
              <span>按 category 聚合</span>
            </div>
          </div>
          <div className="admin-pie-wrap">
            <div className="admin-pie" style={pieStyle} />
            <div className="admin-legend">
              {categories.slice(0, 5).map((item, index) => (
                <div className="admin-legend-item" key={`${item.category}-${index}`}>
                  <span>{item.category}</span>
                  <small>{item.count}</small>
                </div>
              ))}
            </div>
          </div>
        </article>
      </section>

      <section className="admin-card">
        <div className="admin-chart-head">
          <div>
            <h3>Top 规则命中</h3>
            <span>最近 30 天诊断样本</span>
          </div>
        </div>
        <div className="admin-bar-list">
          {topRules.length ? topRules.map((rule) => (
            <div className="admin-bar-item" key={rule.rule_id}>
              <div className="admin-bar-row">
                <span>{rule.name || rule.rule_id}</span>
                <small>{rule.rule_id} · {rule.hits}</small>
              </div>
              <div className="admin-bar-track">
                <span style={{ width: `${barWidth(rule.hits, topRules)}%` }} />
              </div>
            </div>
          )) : <div className="admin-empty">暂无命中数据</div>}
        </div>
      </section>
    </div>
  );
}

function StatCard({ label, value, hint }) {
  return (
    <article className="admin-card">
      <div className="admin-stat-label">{label}</div>
      <div className="admin-stat-value">{value}</div>
      <div className="admin-meta">{hint}</div>
    </article>
  );
}

function buildLinePoints(trend) {
  if (!trend.length) return "";
  const positions = trend.map((_, index) => linePointPosition(trend, index));
  return positions.map(({ x, y }) => `${x},${y}`).join(" ");
}

function linePointPosition(trend, index) {
  const maxValue = Math.max(1, ...trend.map((item) => Number(item.count || 0)));
  const width = 720;
  const height = 180;
  const step = trend.length > 1 ? width / (trend.length - 1) : width / 2;
  const x = trend.length === 1 ? width / 2 : index * step;
  const count = Number(trend[index]?.count || 0);
  const y = height - 24 - (count / maxValue) * 120;
  return { x, y };
}

function buildPieStyle(items) {
  if (!items.length) {
    return {
      background: "conic-gradient(#38bdf8 0 40%, #22c55e 40% 70%, #f59e0b 70% 100%)",
    };
  }
  const total = items.reduce((sum, item) => sum + Number(item.count || 0), 0) || 1;
  const colors = ["#38bdf8", "#22c55e", "#f59e0b", "#a78bfa", "#fb7185", "#f97316"];
  let cursor = 0;
  const stops = items.slice(0, colors.length).map((item, index) => {
    const start = cursor;
    cursor += (Number(item.count || 0) / total) * 100;
    return `${colors[index]} ${start}% ${Math.min(100, cursor)}%`;
  });
  if (cursor < 100) {
    stops.push(`#334155 ${cursor}% 100%`);
  }
  return {
    background: `conic-gradient(${stops.join(", ")})`,
  };
}

function barWidth(value, items) {
  const max = Math.max(1, ...items.map((item) => Number(item.hits || 0)));
  return Math.max(6, Math.round((Number(value || 0) / max) * 100));
}
