import React, { useEffect, useMemo, useState } from "react";
import { Link, Navigate, Outlet, useLocation, useNavigate } from "react-router-dom";
import { clearAuthToken, getSavedUser, setSavedUser } from "../storage.js";
import { getMe, logoutUser } from "../api.js";
import "./admin.css";

const navItems = [
  { to: "/admin", label: "Dashboard", end: true },
  { to: "/admin/users", label: "会员管理" },
  { to: "/admin/llm", label: "LLM 配置" },
  { to: "/admin/diagnoses", label: "诊断记录" },
  { to: "/admin/rules", label: "规则库" },
];

export default function AdminLayout() {
  const location = useLocation();
  const navigate = useNavigate();
  const [status, setStatus] = useState("loading");
  const [user, setUser] = useState(() => getSavedUser());

  useEffect(() => {
    let alive = true;
    getMe()
      .then((fresh) => {
        if (!alive) return;
        setSavedUser(fresh);
        setUser(fresh);
        if (fresh.role === "admin") {
          setStatus("ready");
        } else {
          setStatus("denied");
        }
      })
      .catch(() => {
        if (!alive) return;
        clearAuthToken();
        setUser(null);
        setStatus("denied");
      });
    return () => {
      alive = false;
    };
  }, []);

  const activePath = useMemo(() => {
    const items = [...navItems].sort((left, right) => right.to.length - left.to.length);
    const match = items.find((item) => {
      if (location.pathname === item.to) return true;
      return location.pathname.startsWith(`${item.to}/`);
    });
    return match?.to || "/admin";
  }, [location.pathname]);

  async function handleLogout() {
    try {
      await logoutUser();
    } catch {
      // ignore logout errors
    }
    clearAuthToken();
    navigate("/", { replace: true });
  }

  if (status === "loading") {
    return <div className="admin-loading-screen">正在验证管理员权限...</div>;
  }

  if (status === "denied") {
    return <Navigate replace to="/" />;
  }

  return (
    <div className="admin-app">
      <aside className="admin-sidebar">
        <div className="admin-brand">
          <div className="admin-mark" />
          <div>
            <strong>iPanic Admin</strong>
            <span>管理后台</span>
          </div>
        </div>
        <nav className="admin-nav">
          {navItems.map((item) => (
          <Link
            className={activePath === item.to ? "active" : ""}
            key={item.to}
            to={item.to}
          >
              {item.label}
            </Link>
          ))}
        </nav>
        <div className="admin-sidebar-footer">
          <span>{user?.phone || "管理员"}</span>
          <button className="admin-button ghost" onClick={handleLogout} type="button">
            退出登录
          </button>
        </div>
      </aside>
      <section className="admin-main">
        <header className="admin-topbar">
          <div>
            <p className="admin-eyebrow">Admin Console</p>
            <h1>诊断系统管理后台</h1>
          </div>
          <div className="admin-topbar-meta">
            <span>{user?.phone || ""}</span>
            <span className="admin-pill">Admin</span>
          </div>
        </header>
        <main className="admin-content">
          <Outlet />
        </main>
      </section>
    </div>
  );
}
