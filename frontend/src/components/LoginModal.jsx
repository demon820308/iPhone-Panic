import React, { useEffect, useRef, useState } from "react";
import { loginWithCode, sendVerifyCode } from "../api.js";
import { setAuthToken, setSavedUser } from "../storage.js";

const COUNTDOWN_SECONDS = 60;

export default function LoginModal({ onClose, onLoginSuccess }) {
  const [phone, setPhone] = useState("");
  const [code, setCode] = useState("");
  const [step, setStep] = useState("phone");
  const [countdown, setCountdown] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const timerRef = useRef(null);

  useEffect(() => () => {
    if (timerRef.current) clearInterval(timerRef.current);
  }, []);

  useEffect(() => {
    if (countdown <= 0) {
      if (timerRef.current) clearInterval(timerRef.current);
      return;
    }
    timerRef.current = setInterval(() => {
      setCountdown((prev) => (prev <= 1 ? 0 : prev - 1));
    }, 1000);
    return () => clearInterval(timerRef.current);
  }, [countdown]);

  async function handleSendCode(event) {
    event.preventDefault();
    setError("");
    if (!/^1[3-9]\d{9}$/.test(phone)) {
      setError("请输入有效的手机号。");
      return;
    }
    setLoading(true);
    try {
      await sendVerifyCode(phone);
      setStep("code");
      setCountdown(COUNTDOWN_SECONDS);
    } catch (err) {
      setError(err.message || "暂时无法发送验证码，请稍后再试。");
    } finally {
      setLoading(false);
    }
  }

  async function handleLogin(event) {
    event.preventDefault();
    setError("");
    if (code.length !== 6) {
      setError("请输入 6 位验证码。");
      return;
    }
    setLoading(true);
    try {
      const result = await loginWithCode(phone, code);
      setAuthToken(result.token);
      setSavedUser(result.user);
      onLoginSuccess?.(result.user);
      onClose?.();
    } catch (err) {
      setError(err.message || "登录失败，请检查验证码后重试。");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <form
        className="modal login-modal"
        onClick={(event) => event.stopPropagation()}
        onSubmit={step === "phone" ? handleSendCode : handleLogin}
      >
        <h2>手机号登录</h2>
        <p className="modal-desc">登录后可查看历史记录，并解锁更多诊断次数。</p>

        <label className="line-input">
          手机号
          <input
            autoFocus
            disabled={step === "code"}
            maxLength={11}
            placeholder="请输入 11 位手机号"
            type="tel"
            value={phone}
            onChange={(event) => setPhone(event.target.value)}
          />
        </label>

        {step === "code" && (
          <label className="line-input">
            验证码
            <input
              autoFocus
              maxLength={6}
              placeholder="请输入 6 位验证码"
              type="text"
              value={code}
              onChange={(event) => setCode(event.target.value.replace(/\D/g, "").slice(0, 6))}
            />
          </label>
        )}

        {error && <p className="error">{error}</p>}

        {step === "phone" ? (
          <button className="button primary full" disabled={loading} type="submit">
            {loading ? "发送中..." : "发送验证码"}
          </button>
        ) : (
          <>
            <button className="button primary full" disabled={loading} type="submit">
              {loading ? "登录中..." : "立即登录"}
            </button>
            <button
              className="button secondary full"
              disabled={countdown > 0 || loading}
              type="button"
              onClick={handleSendCode}
            >
              {countdown > 0 ? `${countdown} 秒后可重发` : "重新发送验证码"}
            </button>
          </>
        )}

        <button className="button text" type="button" onClick={onClose}>
          暂不登录，继续使用
        </button>
      </form>
    </div>
  );
}
