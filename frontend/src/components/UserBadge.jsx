import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getMe, logoutUser } from "../api.js";
import { clearAuthToken, getAuthToken, getSavedUser, setSavedUser } from "../storage.js";
import LoginModal from "./LoginModal.jsx";

export default function UserBadge() {
  const [user, setUser] = useState(null);
  const [showLogin, setShowLogin] = useState(false);

  useEffect(() => {
    const token = getAuthToken();
    if (!token) return;

    const cached = getSavedUser();
    if (cached) setUser(cached);

    getMe()
      .then((fresh) => {
        setUser(fresh);
        setSavedUser(fresh);
      })
      .catch(() => {
        clearAuthToken();
        setUser(null);
      });
  }, []);

  function handleLoginSuccess(nextUser) {
    setUser(nextUser);
    setSavedUser(nextUser);
  }

  async function handleLogout() {
    try {
      await logoutUser();
    } catch {
      // Ignore server-side logout failures and clear the session locally.
    }
    clearAuthToken();
    setUser(null);
  }

  if (!user) {
    return (
      <>
        <button className="button text user-badge-login" onClick={() => setShowLogin(true)}>
          登录
        </button>
        {showLogin && (
          <LoginModal
            onClose={() => setShowLogin(false)}
            onLoginSuccess={handleLoginSuccess}
          />
        )}
      </>
    );
  }

  const isVip = user.role === "vip" || user.role === "admin";
  const vipExpiryLabel = user.vip_expires_at ? formatVipExpiry(user.vip_expires_at) : "";

  return (
    <div className="user-badge">
      <span className={isVip ? "vip-tag" : "role-tag"}>{isVip ? "VIP" : "会员"}</span>
      <span className="user-phone">{user.phone}</span>
      {isVip && vipExpiryLabel && <span className="vip-expiry">{vipExpiryLabel}</span>}
      {user.role === "admin" && (
        <Link className="admin-link" to="/admin">
          管理后台
        </Link>
      )}
      <button className="button text" onClick={handleLogout}>
        退出登录
      </button>
    </div>
  );
}

function formatVipExpiry(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  return `到期：${date.toLocaleDateString()}`;
}
