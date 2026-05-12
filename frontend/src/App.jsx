import React, { Suspense, lazy } from "react";
import { Link, Navigate, Route, Routes, useNavigate, useParams } from "react-router-dom";
import { useEffect, useMemo, useRef, useState } from "react";
import {
  diagnoseFile,
  diagnoseImage,
  diagnoseText,
  getImageDiagnosisJob,
  getFullReport,
  getHistory,
  getTechReport,
  startImageDiagnosisJob,
  submitFeedback,
  submitQuestionnaire,
} from "./api.js";
import {
  readDiagnosis,
  saveDiagnosis,
  getAuthToken,
  getGuestRemaining,
  incrementGuestUsage,
} from "./storage.js";
import { formatDeviceModel } from "./deviceNames.js";
import UserBadge from "./components/UserBadge.jsx";
import LoginModal from "./components/LoginModal.jsx";

const supportedTypes = ["panic-full", "panic-base", "SMC", "DCP", "ANS", "Baseband", "Wi-Fi"];
const repairOptions = [
  { value: "Screen", label: "屏幕" },
  { value: "Battery", label: "电池" },
  { value: "Charging Port", label: "充电口" },
  { value: "Front Sensor", label: "前置感应排线" },
  { value: "Camera", label: "摄像头" },
  { value: "Water Damage", label: "进水" },
  { value: "Drop Damage", label: "摔落" },
];
const rebootPatterns = [
  { value: "Screen on", label: "亮屏时" },
  { value: "Lock screen", label: "锁屏时" },
  { value: "Charging", label: "充电时" },
  { value: "Taking photos", label: "拍照时" },
];
const deviceModelOptions = [
  "Unknown",
  "iPhone 7",
  "iPhone 7 Plus",
  "iPhone 8",
  "iPhone 8 Plus",
  "iPhone X",
  "iPhone XR",
  "iPhone XS",
  "iPhone XS Max",
  "iPhone 11",
  "iPhone 11 Pro",
  "iPhone 11 Pro Max",
  "iPhone SE (2nd generation)",
  "iPhone 12 mini",
  "iPhone 12",
  "iPhone 12 Pro",
  "iPhone 12 Pro Max",
  "iPhone 13 mini",
  "iPhone 13",
  "iPhone 13 Pro",
  "iPhone 13 Pro Max",
  "iPhone SE (3rd generation)",
  "iPhone 14",
  "iPhone 14 Plus",
  "iPhone 14 Pro",
  "iPhone 14 Pro Max",
  "iPhone 15",
  "iPhone 15 Plus",
  "iPhone 15 Pro",
  "iPhone 15 Pro Max",
  "iPhone 16",
  "iPhone 16 Plus",
  "iPhone 16 Pro",
  "iPhone 16 Pro Max",
  "iPhone 16e / SE platform reference",
  "iPhone 17",
  "iPhone 17 Air",
  "iPhone 17 Pro",
  "iPhone 17 Pro Max",
];
const iosVersionOptions = [
  "Unknown",
  "iOS 15",
  "iOS 16",
  "iOS 17",
  "iOS 18",
  "iOS 26",
];
const AdminLayout = lazy(() => import("./admin/AdminLayout.jsx"));
const AdminDashboard = lazy(() => import("./admin/Dashboard.jsx"));
const AdminUsers = lazy(() => import("./admin/Users.jsx"));
const AdminLLMConfig = lazy(() => import("./admin/LLMConfig.jsx"));
const AdminDiagnoses = lazy(() => import("./admin/Diagnoses.jsx"));
const AdminRules = lazy(() => import("./admin/Rules.jsx"));

const OCR_STAGE_LABELS = {
  queued: "排队中",
  image_received: "已接收图片",
  image_decoding: "正在解析图片",
  ocr_initializing: "正在加载 OCR 模型",
  ocr_running: "正在执行 OCR",
  ocr_text_ready: "OCR 文本已就绪",
  parsing_log: "正在解析日志",
  matching_rules: "正在匹配规则",
  confidence_calc: "正在计算置信度",
  ai_fallback: "正在执行 AI 补充分析",
  report_generating: "正在生成报告",
  full_report_generating: "正在生成完整报告",
  tech_report_generating: "正在生成技师报告",
  completed: "已完成",
  failed: "失败",
};

const QUESTIONNAIRE_PROGRESS_STAGES = [
  { progress: 20, label: "正在提交问卷", message: "正在将问卷答案发送给诊断引擎。" },
  { progress: 55, label: "正在重新计算诊断", message: "正在结合新增上下文刷新置信度与可疑项。" },
  { progress: 85, label: "正在准备结果", message: "正在生成更新后的结果页与报告。" },
];

const DIAGNOSIS_PROGRESS_STAGES = {
  image: [
    { progress: 10, label: "图片已排队", message: "截图已上传成功，正在等待 OCR 识别。" },
  ],
  file: [
    { progress: 18, label: "正在上传文件", message: "正在将 panic 日志文件发送到服务器。" },
    { progress: 52, label: "正在解析 panic 日志", message: "正在读取 panic 日志并提取关键信号。" },
    { progress: 86, label: "正在准备结果", message: "正在计算诊断置信度并生成报告。" },
  ],
  text: [
    { progress: 16, label: "正在提交文本", message: "正在将粘贴的 panic 日志文本发送到服务器。" },
    { progress: 50, label: "正在分析内容", message: "正在将 panic 日志文本与规则库进行匹配。" },
    { progress: 84, label: "正在准备结果", message: "正在生成诊断摘要和下一步建议。" },
  ],
};

function getOcrStageLabel(stage, message) {
  return OCR_STAGE_LABELS[stage] || message || "处理中";
}

function sanitizeReportText(value) {
  if (typeof value !== "string") return value;
  return value
    .replace(/<think\b[^>]*>[\s\S]*?<\/think>/gi, "")
    .replace(/<analysis\b[^>]*>[\s\S]*?<\/analysis>/gi, "")
    .trim();
}

function stripMarkdownDecorators(value) {
  if (typeof value !== "string") return "";
  return value
    .replace(/```[\s\S]*?```/g, " ")
    .replace(/^#{1,6}\s+/gm, "")
    .replace(/\*\*(.*?)\*\*/g, "$1")
    .replace(/\*(.*?)\*/g, "$1")
    .replace(/`([^`]+)`/g, "$1")
    .replace(/^\s*[-•]\s+/gm, "")
    .replace(/\|/g, " ")
    .replace(/\s{2,}/g, " ")
    .trim();
}

function cleanSummaryLine(value) {
  return stripMarkdownDecorators(sanitizeReportText(value || ""))
    .replace(/\r\n?/g, "\n")
    .replace(/\n{2,}/g, "\n")
    .replace(/\s+:\s+/g, ": ")
    .replace(/[ \t]+\n/g, "\n")
    .trim();
}

function toSentenceCase(value) {
  if (!value) return "";
  return value.charAt(0).toUpperCase() + value.slice(1);
}

function splitMeaningfulLines(value) {
  return cleanSummaryLine(value)
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean);
}

function getFallbackAssessment(diagnosis) {
  const category = diagnosis.category || "未分类重启模式";
  const suspect = diagnosis.primary_suspect || "待进一步确认的硬件链路";
  return `${category}，当前最强信号指向 ${suspect}。`;
}

function getLikelyCause(diagnosis) {
  const suspect = diagnosis.primary_suspect || "硬件不稳定";
  return `当前 panic 日志证据最符合 ${suspect}。建议先结合故障表现与单项隔离测试确认，再避免一次性更换过多部件。`;
}

function getRecommendedAction(diagnosis) {
  const suspect = String(diagnosis.primary_suspect || "").toLowerCase();
  const keywords = (diagnosis.matched_keywords || []).join(" ").toLowerCase();

  if (suspect.includes("display") || suspect.includes("touch") || suspect.includes("gpu") || keywords.includes("mipidsi")) {
    return "建议优先检查显示链路，先确认屏幕排线、座子接触，以及是否有更换屏幕历史，再继续深入主板级排查。";
  }
  if (suspect.includes("battery") || suspect.includes("charging") || keywords.includes("smc")) {
    return "建议优先核查供电链路，重新确认电池健康、充电表现，以及近期是否做过供电相关维修，再决定是否升级到主板诊断。";
  }
  if (suspect.includes("baseband") || suspect.includes("sim") || keywords.includes("baseband")) {
    return "建议围绕蜂窝网络场景复现故障，对比插卡与不插卡时的表现，再优先隔离射频链路，避免大范围盲换硬件。";
  }
  if (suspect.includes("camera") || suspect.includes("sensor") || keywords.includes("ans")) {
    return "建议围绕相关传感器或摄像头场景复现重启，再优先隔离对应模组与排线，避免更换无关部件。";
  }

  return "建议先备份设备，在最明确的触发条件下复现故障，再优先隔离当前置信度最高的硬件链路，避免同时展开多条维修方向。";
}

function getImportantCaveat() {
  return "当前分诊结果基于 panic 日志证据的概率筛查，可用于缩小首个维修方向，但不能直接替代最终的板级结论。";
}

function buildFreeTriageSections(diagnosis) {
  const lines = splitMeaningfulLines(diagnosis.free_report);
  const usefulLines = lines.filter((line) => !/^iphone\s+panic/i.test(line));
  const assessment = usefulLines[0] || getFallbackAssessment(diagnosis);
  const likelyCause = usefulLines.find((line) => /suspect|screen|display|gpu|touch|power|battery|baseband|camera|sensor/i.test(line)) || getLikelyCause(diagnosis);
  const nextSteps = usefulLines.find((line) => /recommend|next step|inspect|verify|check|back up/i.test(line)) || getRecommendedAction(diagnosis);

  return [
    { title: "初步判断", body: assessment },
    { title: "可能原因", body: likelyCause },
    { title: "建议下一步", body: nextSteps },
    { title: "重要说明", body: getImportantCaveat() },
  ];
}

function downloadTextFile(filename, text) {
  const blob = new Blob([text], { type: "text/plain;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

function Shell({ children }) {
  return (
    <div className="app-shell">
      <header className="topbar">
        <Link className="brand" to="/">
          <span className="brand-mark" />
          iPanic Lab
        </Link>
        <nav>
          <Link to="/upload">开始诊断</Link>
          <Link to="/history">历史记录</Link>
          <UserBadge />
        </nav>
      </header>
      <main>{children}</main>
    </div>
  );
}

function Home() {
  return (
    <section className="home-hero">
      <div className="hero-orbit" aria-hidden="true" />
      <div className="hero-copy reveal">
        <p className="eyebrow">Panic 日志智能分析</p>
        <h1>iPhone Panic 日志诊断</h1>
        <p className="hero-subtitle">上传 panic 日志，自动获取维修方向与排查建议。</p>
        <div className="hero-actions">
          <Link className="button primary" to="/upload">立即开始</Link>
          <Link className="button secondary" to="/history">查看历史</Link>
        </div>
      </div>
      <div className="type-ribbon" aria-label="支持的日志类型">
        {supportedTypes.map((type) => <span key={type}>{type}</span>)}
      </div>
    </section>
  );
}

function Upload() {
  const navigate = useNavigate();
  const [tab, setTab] = useState("image");
  const [text, setText] = useState("");
  const [image, setImage] = useState(null);
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [showLogin, setShowLogin] = useState(false);
  const [ocrJob, setOcrJob] = useState(null);
  const [guestRemaining, setGuestRemaining] = useState(() => getGuestRemaining());
  const [submitProgressIndex, setSubmitProgressIndex] = useState(0);
  const handledJobRef = useRef(null);

  const isAuthed = !!getAuthToken();
  const displayRemaining = isAuthed ? null : guestRemaining;
  const isImageJobRunning = ocrJob && ocrJob.status !== "completed" && ocrJob.status !== "failed";
  const nonImageStages = DIAGNOSIS_PROGRESS_STAGES[tab] || [];
  const activeSubmitStage = nonImageStages[Math.min(submitProgressIndex, Math.max(nonImageStages.length - 1, 0))] || null;

  useEffect(() => {
    if (!image) {
      setPreview("");
      return;
    }
    const url = URL.createObjectURL(image);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [image]);

  useEffect(() => {
    if (!ocrJob?.job_id || ocrJob.status === "completed" || ocrJob.status === "failed") {
      return undefined;
    }

    let cancelled = false;

    const poll = async () => {
      try {
        const next = await getImageDiagnosisJob(ocrJob.job_id);
        if (cancelled) return;
        setOcrJob(next);
        if (next.status === "completed" && next.diagnosis && handledJobRef.current !== next.job_id) {
          handledJobRef.current = next.job_id;
          if (!getAuthToken()) {
            incrementGuestUsage();
            setGuestRemaining(getGuestRemaining());
          }
          saveDiagnosis(next.diagnosis);
          navigate(`/confirm/${next.diagnosis.diagnosis_id}`);
        } else if (next.status === "failed") {
          setError(next.error || "图片识别失败，请重试。");
        }
      } catch (err) {
        if (!cancelled) {
          setError(err.message || "无法获取 OCR 进度，请稍后重试。");
        }
      }
    };

    poll();
    const timer = setInterval(poll, 1200);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, [navigate, ocrJob?.job_id, ocrJob?.status]);

  useEffect(() => {
    if (!loading || tab === "image") {
      setSubmitProgressIndex(0);
      return undefined;
    }
    setSubmitProgressIndex(0);
    let current = 0;
    const timer = setInterval(() => {
      current = Math.min(current + 1, nonImageStages.length - 1);
      setSubmitProgressIndex(current);
    }, 900);
    return () => clearInterval(timer);
  }, [loading, tab, nonImageStages.length]);

  function resetImageWorkflow(nextImage = null) {
    setImage(nextImage);
    setOcrJob(null);
    setError("");
    handledJobRef.current = null;
  }

  async function submit(event) {
    event.preventDefault();
    setError("");
    setLoading(true);
    try {
      let result;
      if (tab === "image") {
        if (!image) throw new Error("请选择一张图片。");
        const job = await startImageDiagnosisJob(image);
        setOcrJob(job);
        return;
      } else if (tab === "file") {
        if (!file) throw new Error("请选择 `.ips` 或 `.txt` 文件。");
        result = await diagnoseFile(file);
      } else {
        if (!text.trim()) throw new Error("请先粘贴 panic 日志文本。");
        result = await diagnoseText(text);
      }
      // Track guest usage locally
      if (!getAuthToken()) {
        incrementGuestUsage();
        setGuestRemaining(getGuestRemaining());
      }
      saveDiagnosis(result);
      navigate(`/confirm/${result.diagnosis_id}`);
    } catch (err) {
      if (err.code === "USAGE_LIMIT_EXCEEDED") {
        setShowLogin(true);
      }
      setError(err.message || "诊断失败，请稍后重试。");
    } finally {
      setLoading(false);
    }
  }

  return (
    <Page title="上传 Panic 日志" subtitle="上传截图、日志文件，或直接粘贴原始 panic 文本">
      <form className="panel upload-panel" onSubmit={submit}>
        <div className="tabs">
          {[
            ["image", "上传图片"],
            ["file", "上传文件"],
            ["text", "粘贴文本"],
          ].map(([key, label]) => (
            <button className={tab === key ? "active" : ""} key={key} type="button" onClick={() => setTab(key)}>
              {label}
            </button>
          ))}
        </div>

        {tab === "image" && (
          <label
            className="dropzone"
            onDragOver={(event) => event.preventDefault()}
            onDrop={(event) => {
              event.preventDefault();
              resetImageWorkflow(event.dataTransfer.files?.[0] || null);
            }}
          >
            <input accept="image/png,image/jpeg" type="file" onChange={(event) => resetImageWorkflow(event.target.files?.[0] || null)} />
            {preview ? <img alt="截图预览" src={preview} /> : <span>将 JPEG/PNG 截图拖到这里，或点击选择文件。</span>}
          </label>
        )}

        {tab === "file" && (
          <label className="file-picker">
            <input accept=".ips,.txt,text/plain" type="file" onChange={(event) => setFile(event.target.files?.[0] || null)} />
            <span>{file ? file.name : "选择 `.ips` 或 `.txt` 格式的 panic 日志文件"}</span>
          </label>
        )}

        {tab === "text" && (
          <textarea
            className="log-textarea"
            placeholder="请在这里粘贴 panic 日志文本..."
            value={text}
            onChange={(event) => setText(event.target.value)}
          />
        )}

        <details className="guide">
          <summary>如何找到 panic 日志？</summary>
          <p>打开“设置”→“隐私与安全性”→“分析与改进”→“分析数据”，查找以 `panic-full` 或 `panic-base` 开头的条目。</p>
        </details>

        {error && <p className="error">{error}</p>}
        {displayRemaining !== null && (
          <p className="usage-hint">今日还可免费诊断 {displayRemaining} 次。</p>
        )}
        {loading && tab !== "image" && activeSubmitStage && (
          <section className="ocr-progress running">
            <div className="ocr-progress-head">
              <strong>{activeSubmitStage.label}</strong>
              <span>{activeSubmitStage.progress}%</span>
            </div>
            <div className="ocr-progress-bar" aria-hidden="true">
              <span style={{ width: `${activeSubmitStage.progress}%` }} />
            </div>
            <p>{activeSubmitStage.message}</p>
          </section>
        )}
        {ocrJob && (
          <section className={`ocr-progress ${ocrJob.status}`}>
            <div className="ocr-progress-head">
              <strong>{getOcrStageLabel(ocrJob.stage, ocrJob.message)}</strong>
              <span>{Math.max(0, Math.min(100, ocrJob.progress || 0))}%</span>
            </div>
            <div className="ocr-progress-bar" aria-hidden="true">
              <span style={{ width: `${Math.max(0, Math.min(100, ocrJob.progress || 0))}%` }} />
            </div>
            <p>{ocrJob.message}</p>
            {ocrJob.error && <p className="error">{ocrJob.error}</p>}
            {ocrJob.status === "failed" && (
              <button
                className="button secondary full"
                type="button"
                onClick={() => {
                  setOcrJob(null);
                  setError("");
                  handledJobRef.current = null;
                }}
              >
                重新识别
              </button>
            )}
          </section>
        )}
        <button className="button primary full" disabled={loading || isImageJobRunning} type="submit">
          {loading ? "提交中..." : isImageJobRunning ? "识别进行中..." : "开始诊断"}
        </button>
      </form>
      {showLogin && (
        <LoginModal
          onClose={() => setShowLogin(false)}
          onLoginSuccess={() => {
            setShowLogin(false);
            setGuestRemaining(null);
          }}
        />
      )}
    </Page>
  );
}

function Confirm() {
  const { id } = useParams();
  const navigate = useNavigate();
  const diagnosis = readDiagnosis(id);
  const [device, setDevice] = useState(normalizeDeviceSelection(diagnosis?.parsed_device));
  const [ios, setIos] = useState(normalizeIosSelection(diagnosis?.parsed_ios));

  if (!diagnosis) return <MissingState />;

  return (
    <Page className="confirm-page" title="确认识别结果" subtitle="继续前请核对识别出的日志类型、设备型号、系统版本和关键 OCR 文本。">
      <section className="panel stack">
        {diagnosis.ocr_text && <div className="warning">当前结果来自 OCR 识别，请重点复核高亮文本是否准确。</div>}
        <InfoGrid items={[
          ["日志类型", diagnosis.log_type || "未知"],
          ["识别设备", displayDevice(diagnosis.parsed_device, { includeRaw: true })],
          ["分类", diagnosis.category || "待确认"],
          ["主要可疑项", diagnosis.primary_suspect || "待确认"],
        ]} />
        <div className="form-grid">
          <label>设备型号
            <select value={device} onChange={(event) => setDevice(event.target.value)}>
              {buildSelectOptions(deviceModelOptions, device).map((option) => <option key={option} value={option}>{displayDeviceOption(option)}</option>)}
            </select>
          </label>
          <label>iOS 版本
            <select value={ios} onChange={(event) => setIos(event.target.value)}>
              {buildSelectOptions(iosVersionOptions, ios).map((option) => <option key={option} value={option}>{displayIosOption(option)}</option>)}
            </select>
          </label>
        </div>
        <KeywordList keywords={diagnosis.matched_keywords} />
        <CodeBlock text={diagnosis.ocr_text || diagnosis.free_report || diagnosis.primary_suspect} keywords={diagnosis.matched_keywords} />
        <div className="split-actions">
          <button className="button primary" onClick={() => {
            saveDiagnosis({ ...diagnosis, parsed_device: device, parsed_ios: ios });
            navigate(`/questionnaire/${id}`);
          }}>确认并继续</button>
          <Link className="button secondary" to="/upload">重新上传</Link>
        </div>
      </section>
    </Page>
  );
}

function Questionnaire() {
  const { id } = useParams();
  const navigate = useNavigate();
  const diagnosis = readDiagnosis(id);
  const suggestedQuestions = (diagnosis?.suggested_questions?.length
    ? diagnosis.suggested_questions
    : ["重启是否只在固定场景发生？"])
    .filter((question) => !isRedundantDisplayQuestion(question))
    .map((question) => ({
      key: question,
      label: getDisplayQuestion(question),
    }));
  const [answers, setAnswers] = useState({
    backed_up: "",
    multiple_panics: "",
    device_model: normalizeDeviceSelection(diagnosis?.parsed_device),
    ios_version: normalizeIosSelection(diagnosis?.parsed_ios),
    reboot_pattern: [],
    repair_history: [],
    additional_notes: "",
  });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [progressIndex, setProgressIndex] = useState(0);

  if (!diagnosis) return <MissingState />;

  const toggleRepair = (item) => {
    setAnswers((current) => ({
      ...current,
      repair_history: current.repair_history.includes(item)
        ? current.repair_history.filter((value) => value !== item)
        : [...current.repair_history, item],
    }));
  };

  const toggleRebootPattern = (item) => {
    setAnswers((current) => ({
      ...current,
      reboot_pattern: current.reboot_pattern.includes(item)
        ? current.reboot_pattern.filter((value) => value !== item)
        : [...current.reboot_pattern, item],
    }));
  };

  useEffect(() => {
    if (!loading) {
      setProgressIndex(0);
      return undefined;
    }
    setProgressIndex(0);
    let current = 0;
    const timer = setInterval(() => {
      current = Math.min(current + 1, QUESTIONNAIRE_PROGRESS_STAGES.length - 1);
      setProgressIndex(current);
    }, 900);
    return () => clearInterval(timer);
  }, [loading]);

  async function submit(event) {
    event.preventDefault();
    setError("");
    if (!answers.backed_up || !answers.multiple_panics || !answers.reboot_pattern.length) {
      setError("提交前请先填写备份状态、是否存在多个 panic 以及重启触发场景。");
      return;
    }
    setLoading(true);
    try {
      const result = await submitQuestionnaire(id, answers);
      saveDiagnosis(result);
      navigate(`/result/${id}`);
    } catch (err) {
      setError(err.message || "提交失败，请稍后重试。");
    } finally {
      setLoading(false);
    }
  }

  return (
    <Page className="questionnaire-page" title="补充问卷" subtitle="补充重启触发场景和维修历史，帮助系统进一步收窄诊断范围。">
      <form className="panel stack" onSubmit={submit}>
        <section className="questionnaire-intro">
          <div>
            <span className="questionnaire-kicker">当前诊断</span>
            <strong>{diagnosis.primary_suspect || "主要可疑项待确认"}</strong>
          </div>
          <div>
            <span className="questionnaire-kicker">识别设备</span>
            <strong>{displayDevice(diagnosis.parsed_device, { includeRaw: true })}</strong>
          </div>
          <div>
            <span className="questionnaire-kicker">识别 iOS</span>
            <strong>{displayIosOption(diagnosis.parsed_ios || "Unknown")}</strong>
          </div>
        </section>
        <Question title="建议补充问题">
          <p className="question-help">尽量记录客户观察到的现象，帮助系统更快锁定问题方向。</p>
          {suggestedQuestions.map((question, index) => (
            <label className="follow-up-item" key={question.key}>
              <span>{index + 1}. {question.label}</span>
              <textarea
                rows={2}
                onChange={(event) => setAnswers({ ...answers, [question.key]: event.target.value })}
                placeholder="补充现象表现、发生时机，以及是否有明显加重或缓解条件。"
              />
            </label>
          ))}
        </Question>
        <Question title="基础问题">
          <RadioRow label="设备是否已备份？" name="backed_up" options={[{ value: "Yes", label: "是" }, { value: "No", label: "否" }]} value={answers.backed_up} onChange={(value) => setAnswers({ ...answers, backed_up: value })} variant="card" />
          <RadioRow label="是否存在多个 panic 日志？" name="multiple_panics" options={[{ value: "Yes", label: "是" }, { value: "No", label: "否" }]} value={answers.multiple_panics} onChange={(value) => setAnswers({ ...answers, multiple_panics: value })} variant="card" />
          <div className="form-grid">
            <label className="line-input">设备型号
              <select value={answers.device_model} onChange={(event) => setAnswers({ ...answers, device_model: event.target.value })}>
                {buildSelectOptions(deviceModelOptions, answers.device_model).map((model) => <option key={model} value={model}>{displayDeviceOption(model)}</option>)}
              </select>
            </label>
            <label className="line-input">iOS 版本
              <select value={answers.ios_version} onChange={(event) => setAnswers({ ...answers, ios_version: event.target.value })}>
                {buildSelectOptions(iosVersionOptions, answers.ios_version).map((version) => <option key={version} value={version}>{displayIosOption(version)}</option>)}
              </select>
            </label>
          </div>
        </Question>
        <Question title="重启通常在什么场景发生？">
          <p className="question-help">可多选，例如亮屏、锁屏、充电或拍照时。</p>
          <div className="chip-grid">
            {rebootPatterns.map((item) => (
              <button
                className={answers.reboot_pattern.includes(item.value) ? "chip selected" : "chip"}
                key={item.value}
                type="button"
                onClick={() => toggleRebootPattern(item.value)}
              >
                {item.label}
              </button>
            ))}
          </div>
        </Question>
        <Question title="维修历史">
          <p className="question-help">可多选，填写适用的维修记录或受损情况。</p>
          <div className="chip-grid">
            {repairOptions.map((item) => (
              <button className={answers.repair_history.includes(item.value) ? "chip selected" : "chip"} key={item.value} type="button" onClick={() => toggleRepair(item.value)}>
                {item.label}
              </button>
            ))}
          </div>
        </Question>
        <Question title="补充说明">
          <label className="line-input">还有什么值得告诉维修人员的信息？
            <textarea
              rows={3}
              value={answers.additional_notes}
              onChange={(event) => setAnswers({ ...answers, additional_notes: event.target.value })}
              placeholder="例如：近期进水、使用第三方配件、摄像头附近发热、仅在充电时重启等。"
            />
          </label>
        </Question>
        {error && <p className="error">{error}</p>}
        {loading && (
          <section className="ocr-progress running">
            <div className="ocr-progress-head">
              <strong>{QUESTIONNAIRE_PROGRESS_STAGES[progressIndex].label}</strong>
              <span>{QUESTIONNAIRE_PROGRESS_STAGES[progressIndex].progress}%</span>
            </div>
            <div className="ocr-progress-bar" aria-hidden="true">
              <span style={{ width: `${QUESTIONNAIRE_PROGRESS_STAGES[progressIndex].progress}%` }} />
            </div>
            <p>{QUESTIONNAIRE_PROGRESS_STAGES[progressIndex].message}</p>
          </section>
        )}
        <button className="button primary full" disabled={loading} type="submit">{loading ? "提交中..." : "提交诊断补充信息"}</button>
      </form>
    </Page>
  );
}

function normalizeDeviceSelection(value = "") {
  const formatted = formatDeviceModel(value);
  return formatted || String(value || "").trim() || "Unknown";
}

function normalizeIosSelection(value = "") {
  const text = String(value || "")
    .replace(/\\r\\n|\\n|\\r|\r\n|\n|\r/g, "\n")
    .split("\n")[0]
    .replace(/\b(?:Kernel(?:\s+Version)?|Fileset\s+Kernelcache|KernelCache|Debugger\s+message|panicString|panic)\b.*$/i, "")
    .trim();
  if (!text) return "Unknown";
  if (/^ios\s+/i.test(text)) return text.replace(/^ios\s+/i, "iOS ");
  if (/^\d+(\.\d+)*$/.test(text)) return `iOS ${text}`;
  return text;
}

function inferIosFamilyFromBuild(value = "") {
  const normalized = normalizeIosSelection(value);
  const match = normalized.match(/^(\d{2})[A-Z]/i);
  if (!match) return "";

  const buildTrain = match[1];
  const mapping = {
    19: "iOS 15.x",
    20: "iOS 16.x",
    21: "iOS 17.x",
    22: "iOS 18.x",
  };
  return mapping[buildTrain] || "";
}

function buildSelectOptions(baseOptions, currentValue) {
  const current = String(currentValue || "").trim();
  const options = [...baseOptions];
  if (current && !options.includes(current)) {
    options.splice(1, 0, current);
  }
  return options;
}

function displayDevice(value, options = {}) {
  return formatDeviceModel(value, options) || "未知设备";
}

function displayDeviceOption(value) {
  return value === "Unknown" ? "未知" : value;
}

function displayIosOption(value) {
  if (value === "Unknown") return "未知";
  const normalized = normalizeIosSelection(value);
  const inferred = inferIosFamilyFromBuild(normalized);
  return inferred ? `${inferred} (${normalized})` : normalized;
}

function isUnknownLikeDevice(value) {
  const text = String(value || "").trim();
  if (!text) return true;
  const formatted = formatDeviceModel(text);
  const normalized = String(formatted || text).trim().toLowerCase();
  return normalized === "unknown" || normalized === "未知设备" || normalized === "未知";
}

function isUnknownLikeIos(value) {
  const normalized = normalizeIosSelection(value);
  return !normalized || normalized === "Unknown" || normalized === "未知";
}

function formatReportDeviceSummary(diagnosis) {
  const deviceText = diagnosis?.parsed_device || "";
  const iosText = diagnosis?.parsed_ios || "";
  const formattedDevice = displayDevice(deviceText, { includeRaw: true });

  if (!isUnknownLikeDevice(deviceText) && formattedDevice !== "未知设备") {
    return formattedDevice;
  }

  const fallbackDevice = displayDeviceOption(normalizeDeviceSelection(deviceText));
  if (!fallbackDevice || fallbackDevice === "未知" || fallbackDevice === "未知设备") {
    return "未知设备";
  }

  const iosDisplay = isUnknownLikeIos(iosText) ? "" : displayIosOption(normalizeIosSelection(iosText));
  return iosDisplay ? `${fallbackDevice} · ${iosDisplay}` : fallbackDevice;
}

function Result() {
  const { id } = useParams();
  const diagnosis = readDiagnosis(id);
  const [techReport, setTechReport] = useState("");

  if (!diagnosis) return <MissingState />;

  const triageSections = buildFreeTriageSections(diagnosis);
  const nextAction = triageSections.find((section) => section.title === "建议下一步")?.body || getRecommendedAction(diagnosis);
  const evidenceItems = [
    ["设备", displayDevice(diagnosis.parsed_device, { includeRaw: true })],
    ["系统版本", displayIosOption(diagnosis.parsed_ios || "Unknown")],
    ["日志类型", diagnosis.log_type || "未知"],
  ];

  return (
    <Page className="result-page" title="免费分诊结果" subtitle="先查看最可能的故障方向、当前置信度，以及进一步维修前最稳妥的下一步。">
      <section className="panel conclusion">
        <div className="triage-hero">
          <div className="triage-copy">
            <p className="eyebrow">诊断结论</p>
            <h2>{diagnosis.category || "分类待确认"}</h2>
            <p className="triage-suspect">主要可疑项：{diagnosis.primary_suspect || "等待更多证据"}</p>
          </div>
          <div className="triage-next-step">
            <span>下一步建议</span>
            <strong>{nextAction}</strong>
          </div>
        </div>
        <ConfidenceBar confidence={diagnosis.confidence} />

        <div className="result-block">
          <div className="result-block-head">
            <h3>分诊结论</h3>
            <p>用于第一步维修判断的简要摘要。</p>
          </div>
          <div className="triage-sections">
            {triageSections.map((section) => (
              <article className="triage-section-card" key={section.title}>
                <h4>{section.title}</h4>
                <p>{section.body}</p>
              </article>
            ))}
          </div>
        </div>

        <div className="result-block">
          <div className="result-block-head">
            <h3>证据与备注</h3>
            <p>来自本次 panic 日志分析的辅助信息。</p>
          </div>
          <InfoGrid items={evidenceItems} />
          <div className="evidence-chips">
            <span className="evidence-label">命中信号</span>
            <KeywordList keywords={diagnosis.matched_keywords} />
          </div>
        </div>

        <div className="result-block advanced-actions">
          <div className="result-block-head">
            <h3>进阶操作</h3>
            <p>当你需要更深入的维修细节或交接给技师时，再继续查看下方内容。</p>
          </div>
          <div className="unlock subtle">
            <Link className="button pay soft-pay" to={`/report/${id}`}>查看完整诊断报告</Link>
            <ul>
              <li>查看证据与故障现象之间的对应关系</li>
              <li>获取推荐维修顺序及风险提示</li>
              <li>准备更清晰的技师交接内容</li>
            </ul>
          </div>
          <button className="button secondary full" onClick={async () => setTechReport(sanitizeReportText((await getTechReport(id)).report))}>生成技师报告</button>
        </div>

        {techReport && (
          <div className="result-block">
            <div className="result-block-head">
              <h3>技师报告</h3>
              <p>用于维修门店排障交接的生成文本。</p>
            </div>
            <CodeBlock text={techReport} keywords={diagnosis.matched_keywords} />
          </div>
        )}

        <p className="disclaimer">当前分诊结果基于 panic 日志证据，可帮助缩小首个维修方向；最终确认仍需结合故障现象与硬件隔离测试。</p>
      </section>
    </Page>
  );
}

function Report() {
  const { id } = useParams();
  const [report, setReport] = useState("");
  const [error, setError] = useState("");
  const [feedbackOpen, setFeedbackOpen] = useState(false);
  const [showLogin, setShowLogin] = useState(false);
  const [reloadKey, setReloadKey] = useState(0);

  function handleDownload() {
    if (!report) return;
    downloadTextFile(`iphone-panic-report-${id}.txt`, report);
  }

  useEffect(() => {
    setError("");
    setReport("");
    getFullReport(id)
      .then((data) => {
        setReport(sanitizeReportText(data.report));
        setShowLogin(false);
      })
      .catch((err) => {
        setError(err.message);
        if (err.code === "AUTH_REQUIRED" || err.code === "PAYMENT_REQUIRED") {
          setShowLogin(true);
        }
      });
  }, [id, reloadKey]);

  const sections = splitReport(report);
  return (
    <Page title="完整诊断报告" subtitle={`报告编号：${id}`}>
      <section className="panel stack">
        {error ? (
          <div className="empty-state">
            <h2>完整报告尚未解锁</h2>
            <p>{error}</p>
            <ul>
              <li>游客需先登录后才能查看历史记录和完整报告。</li>
              <li>非 VIP 账号需升级后才能打开完整报告。</li>
            </ul>
            <Link className="button primary" to={`/result/${id}`}>返回分诊结果</Link>
            <button className="button secondary" onClick={() => setShowLogin(true)} type="button">
              登录 / 升级会员
            </button>
          </div>
        ) : !report ? <Skeleton /> : (
          <>
            <InfoGrid items={[["生成时间", new Date().toLocaleString()], ["设备", formatReportDeviceSummary(readDiagnosis(id))]]} />
            {sections.map((section) => (
              <article className="report-section" key={section.title}>
                <h3>{section.title}</h3>
                <ReportBody text={section.body} />
              </article>
            ))}
            <div className="split-actions">
              <button className="button secondary" onClick={() => getTechReport(id).then((data) => navigator.clipboard?.writeText(sanitizeReportText(data.report)))}>复制技师报告</button>
              <button className="button secondary" onClick={() => setFeedbackOpen(true)}>提交维修反馈</button>
              <button className="button primary" onClick={handleDownload}>下载报告</button>
            </div>
          </>
        )}
      </section>
      {showLogin && (
        <LoginModal
          onClose={() => setShowLogin(false)}
          onLoginSuccess={() => {
            setShowLogin(false);
            setReloadKey((value) => value + 1);
          }}
        />
      )}
      {feedbackOpen && <FeedbackModal id={id} onClose={() => setFeedbackOpen(false)} />}
    </Page>
  );
}

function History() {
  const [query, setQuery] = useState("");
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [showLogin, setShowLogin] = useState(false);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    const handle = setTimeout(() => {
      setLoading(true);
      getHistory(query.trim())
        .then((data) => {
          setItems(data.items || []);
          setError("");
          setShowLogin(false);
        })
        .catch((err) => {
          setError(err.message);
          if (err.code === "AUTH_REQUIRED") {
            setShowLogin(true);
          }
        })
        .finally(() => setLoading(false));
    }, 250);
    return () => clearTimeout(handle);
  }, [query, reloadKey]);

  return (
    <Page title="历史记录" subtitle="查看当前浏览器用户标识关联的过往诊断记录。">
      <section className="panel stack">
        <input className="search" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="按设备型号搜索，例如 iPhone 13" />
        {loading && <Skeleton />}
        {error && <p className="error">{error}</p>}
        {!loading && !items.length && !error && <div className="empty-state">暂时还没有诊断记录。</div>}
        <div className="history-list">
          {items.map((item) => (
            <Link
              className="history-item"
              key={item.id}
              onClick={() => saveDiagnosis(historyItemToDiagnosis(item))}
              to={`/report/${item.id}`}
            >
              <span>{new Date(item.created_at).toLocaleString()}</span>
              <strong>{displayDevice(item.device_model, { includeRaw: true })} · {item.category || "未分类"}</strong>
              <small>{item.primary_suspect || "待确认"} · 免费分诊 · {item.confidence_label || "置信度待确认"}</small>
            </Link>
          ))}
        </div>
      </section>
      {showLogin && (
        <LoginModal
          onClose={() => setShowLogin(false)}
          onLoginSuccess={() => {
            setShowLogin(false);
            setReloadKey((value) => value + 1);
          }}
        />
      )}
    </Page>
  );
}

function FeedbackModal({ id, onClose }) {
  const [actualResult, setActualResult] = useState("");
  const [recurrence, setRecurrence] = useState(false);
  const [notes, setNotes] = useState("");
  const [message, setMessage] = useState("");

  async function submit(event) {
    event.preventDefault();
    await submitFeedback(id, {
      actual_result: actualResult,
      recurrence,
      technician_notes: notes,
    });
    setMessage("反馈已提交，感谢补充维修结果。");
  }

  return (
    <div className="modal-backdrop">
      <form className="modal" onSubmit={submit}>
        <h2>提交维修反馈</h2>
        <textarea required value={actualResult} onChange={(event) => setActualResult(event.target.value)} placeholder="实际维修结果" />
        <label className="toggle"><input checked={recurrence} type="checkbox" onChange={(event) => setRecurrence(event.target.checked)} /> 是否复发</label>
        <textarea value={notes} onChange={(event) => setNotes(event.target.value)} placeholder="补充说明" />
        {message && <p className="success">{message}</p>}
        <div className="split-actions">
          <button className="button primary" type="submit">提交反馈</button>
          <button className="button secondary" type="button" onClick={onClose}>关闭</button>
        </div>
      </form>
    </div>
  );
}

function Page({ title, subtitle, children, className = "" }) {
  return (
    <div className={`page reveal ${className}`.trim()}>
      <div className="page-heading">
        <p className="eyebrow">诊断流程</p>
        <h1>{title}</h1>
        <p>{subtitle}</p>
      </div>
      {children}
    </div>
  );
}

function Question({ title, children }) {
  return <fieldset className="question"><legend>{title}</legend>{children}</fieldset>;
}

function getDisplayQuestion(question) {
  const normalized = String(question || "").trim();
  if (!normalized) return "";

  if (normalized.includes("是否换过屏") || normalized.includes("重启发生在亮屏、锁屏、充电还是相机")) {
    return "重启通常在什么场景发生？可多选：亮屏、锁屏、充电或拍照时。";
  }

  return normalized;
}

function isRedundantDisplayQuestion(question) {
  const normalized = String(question || "").trim();
  return normalized.includes("是否换过屏") || normalized.includes("重启发生在亮屏、锁屏、充电还是相机");
}

function RadioRow({ label, name, options, value, onChange, variant = "default" }) {
  return (
    <div className={`radio-row ${variant}`}>
      {label && <span>{label}</span>}
      {options.map((option) => (
        <label key={typeof option === "string" ? option : option.value}>
          <input checked={value === (typeof option === "string" ? option : option.value)} name={name} type="radio" onChange={() => onChange(typeof option === "string" ? option : option.value)} />
          {typeof option === "string" ? option : option.label}
        </label>
      ))}
    </div>
  );
}

function InfoGrid({ items }) {
  return (
    <div className="info-grid">
      {items.map(([label, value]) => (
        <div key={label}><span>{label}</span><strong>{value}</strong></div>
      ))}
    </div>
  );
}

function KeywordList({ keywords = [] }) {
  if (!keywords.length) return <div className="keyword-list"><span>暂未命中关键词。</span></div>;
  return <div className="keyword-list">{keywords.map((keyword, index) => <span className={`keyword k${index % 4}`} key={`${keyword}-${index}`}>{keyword}</span>)}</div>;
}

function CodeBlock({ text = "", keywords = [] }) {
  const parts = useMemo(() => highlightParts(text, keywords), [text, keywords]);
  return (
    <pre className="code-block"><code>{parts.map((part, index) => part.hit ? <mark key={index}>{part.text}</mark> : <span key={index}>{part.text}</span>)}</code></pre>
  );
}

function ReportBody({ text = "" }) {
  const normalized = normalizeFullReportMarkdown(text);
  if (!normalized) return null;

  const nodes = [];
  const codeRegex = /```([\s\S]*?)```/g;
  let lastIndex = 0;
  let match;

  const pushTextBlocks = (segment, prefix) => {
    const blocks = segment.split(/\n{2,}/).map((item) => item.trim()).filter(Boolean);
    blocks.forEach((block, index) => {
      const key = `${prefix}-${index}`;
      if (/^#\s+/.test(block)) {
        nodes.push(<h3 className="report-title" key={key}>{stripInlineReportMarkdown(block.replace(/^#\s+/, "").trim())}</h3>);
        return;
      }
      if (/^##\s+/.test(block)) {
        nodes.push(<h4 className="report-heading" key={key}>{stripInlineReportMarkdown(block.replace(/^##\s+/, "").trim())}</h4>);
        return;
      }
      if (/^###\s+/.test(block)) {
        nodes.push(<h4 className="report-subheading" key={key}>{stripInlineReportMarkdown(block.replace(/^###\s+/, "").trim())}</h4>);
        return;
      }
      if (block.split("\n").every((line) => /^-\s*[^:：]{1,24}\s*[:：]\s*.+$/.test(line.trim()))) {
        nodes.push(
          <ul className="report-list report-meta-list" key={key}>
            {block.split("\n").map((line, lineIndex) => <li key={`${key}-li-${lineIndex}`}>{stripInlineReportMarkdown(line.replace(/^- /, "").trim())}</li>)}
          </ul>
        );
        return;
      }
      if (block.split("\n").every((line) => line.trim().startsWith("- "))) {
        nodes.push(
          <ul className="report-list" key={key}>
            {block.split("\n").map((line, lineIndex) => <li key={`${key}-li-${lineIndex}`}>{stripInlineReportMarkdown(line.replace(/^- /, "").trim())}</li>)}
          </ul>
        );
        return;
      }
      if (block.split("\n").every((line) => /^\d+\.\s+/.test(line.trim()))) {
        nodes.push(
          <ol className="report-list ordered" key={key}>
            {block.split("\n").map((line, lineIndex) => <li key={`${key}-li-${lineIndex}`}>{stripInlineReportMarkdown(line.replace(/^\d+\.\s+/, "").trim())}</li>)}
          </ol>
        );
        return;
      }
      if (block.split("\n").every((line) => line.trim().startsWith(">"))) {
        nodes.push(
          <blockquote className="report-quote" key={key}>
            {stripInlineReportMarkdown(block.split("\n").map((line) => line.replace(/^>\s?/, "")).join("\n"))}
          </blockquote>
        );
        return;
      }
      if ((block.includes("|") && block.includes("\n")) || /^\|.+\|$/m.test(block)) {
        nodes.push(<pre className="report-table" key={key}>{block}</pre>);
        return;
      }
      nodes.push(<p className="report-paragraph" key={key}>{stripInlineReportMarkdown(block)}</p>);
    });
  };

  while ((match = codeRegex.exec(normalized)) !== null) {
    const plain = normalized.slice(lastIndex, match.index);
    if (plain.trim()) {
      pushTextBlocks(plain, `plain-${lastIndex}`);
    }
    nodes.push(
      <pre className="report-code" key={`code-${match.index}`}>
        <code>{match[1].trim()}</code>
      </pre>
    );
    lastIndex = match.index + match[0].length;
  }

  const rest = normalized.slice(lastIndex);
  if (rest.trim()) {
    pushTextBlocks(rest, `tail-${lastIndex}`);
  }

  return <div className="report-body">{nodes}</div>;
}

function ConfidenceBar({ confidence = {} }) {
  const score = Number(confidence.score || 0);
  const tone = score >= 75 ? "success" : score >= 50 ? "warning" : "danger";
  return (
    <div className={`confidence ${tone}`}>
      <div className="confidence-meta">
        <strong>{score}%</strong>
        <span>{confidence.label || "置信度"} · {confidence.evidence_level || "证据等级待确认"}</span>
      </div>
      <div className="confidence-track"><span style={{ width: `${Math.max(0, Math.min(100, score))}%` }} /></div>
    </div>
  );
}

function Skeleton() {
  return <div className="skeleton"><span /><span /><span /></div>;
}

function MissingState() {
  return (
    <Page title="未找到诊断记录" subtitle="此页面依赖当前浏览器会话中保存的诊断记录。">
      <section className="panel empty-state">
        <p>请重新上传 panic 日志，开始一次新的诊断。</p>
        <Link className="button primary" to="/upload">重新上传</Link>
      </section>
    </Page>
  );
}

function splitReport(report) {
  if (!report) return [];
  const normalized = normalizeFullReportMarkdown(report);
  if (!normalized) return [];

  const sections = [];
  const headingRegex = /^##\s+(.+)$/gm;
  const headings = [...normalized.matchAll(headingRegex)];

  if (!headings.length) {
    return [{ title: "报告", body: normalized }];
  }

  const preface = normalized.slice(0, headings[0].index).trim();
  if (preface) {
    const lines = preface.split("\n").map((line) => line.trim()).filter(Boolean);
    const titleLine = lines.find((line) => line.startsWith("# "));
    const title = titleLine ? titleLine.replace(/^#\s+/, "").trim() : "概览";
    const body = lines.filter((line) => line !== titleLine && line !== "---").join("\n");
    if (body.trim()) {
      sections.push({ title, body: body.trim() });
    }
  }

  headings.forEach((heading, index) => {
    const title = heading[1].trim();
    const start = (heading.index ?? 0) + heading[0].length;
    const end = index + 1 < headings.length ? (headings[index + 1].index ?? normalized.length) : normalized.length;
    const body = normalized.slice(start, end).replace(/^\n+/, "").replace(/\n+$/, "").trim();
    if (body) {
      sections.push({ title, body });
    }
  });

  return sections;
}

function stripInlineReportMarkdown(text = "") {
  return String(text || "")
    .replace(/\*\*(.*?)\*\*/g, "$1")
    .replace(/__(.*?)__/g, "$1")
    .replace(/`([^`]+)`/g, "$1")
    .replace(/\[(.*?)\]\(.*?\)/g, "$1")
    .replace(/\s{2,}/g, " ")
    .trim();
}

function normalizeFullReportMarkdown(report) {
  if (!report) return "";

  const cleaned = sanitizeReportText(report)
    .replace(/\r\n?/g, "\n")
    .replace(/\n---+\n/g, "\n\n")
    .trim();
  if (!cleaned) return "";

  const lines = cleaned.split("\n").map((line) => line.trimEnd());
  const normalizedLines = [];
  let currentSection = "";

  for (const rawLine of lines) {
    const line = rawLine.trim();
    if (!line) {
      normalizedLines.push("");
      continue;
    }

    const headingFromBrackets = line.match(/^[【\[]\s*([一二三四五六七八九十]+[、.．]\s*.+?)\s*[】\]]$/);
    if (headingFromBrackets) {
      currentSection = headingFromBrackets[1].replace(/\s+/g, " ").trim();
      normalizedLines.push(`## ${currentSection}`);
      continue;
    }

    const headingFromBold = line.match(/^\*\*\s*([一二三四五六七八九十]+[、.．]\s*.+?)\s*\*\*$/);
    if (headingFromBold) {
      currentSection = headingFromBold[1].replace(/\s+/g, " ").trim();
      normalizedLines.push(`## ${currentSection}`);
      continue;
    }

    const plainHeading = line.match(/^(?:#\s*)?([一二三四五六七八九十]+[、.．]\s*.+)$/);
    if (plainHeading && /结论|依据|建议|匹配|处理|风险|信息|说明|步骤|方向/.test(plainHeading[1])) {
      currentSection = plainHeading[1].replace(/\s+/g, " ").trim();
      normalizedLines.push(`## ${currentSection}`);
      continue;
    }

    const disclaimerHeading = line.match(/^\*?\*?\s*免责声明\s*\*?\*?$/);
    if (disclaimerHeading) {
      currentSection = "七、免责声明";
      normalizedLines.push(`## ${currentSection}`);
      continue;
    }

    const titleLine = line
      .replace(/^\*\*\s*/, "")
      .replace(/\s*\*\*$/, "")
      .replace(/^[【\[]\s*/, "")
      .replace(/\s*[】\]]$/, "");
    if (/^(报告|iPhone Panic Log 诊断报告|iPhone Panic Log 完整诊断报告|完整诊断报告)$/i.test(titleLine)) {
      continue;
    }

    const kvBoldMatch = line.match(/^\*\*\s*([^*：:]{1,24})\s*[：:]\s*\*\*\s*(.+)$/);
    if (kvBoldMatch) {
      normalizedLines.push(`- ${kvBoldMatch[1].trim()}：${kvBoldMatch[2].trim()}`);
      continue;
    }

    if (/还需要补充的信息|补充信息/.test(currentSection) && !/^[-*]\s+/.test(line) && !/^\d+\.\s+/.test(line)) {
      if (/[？?]$/.test(line) || line.includes("是否") || line.includes("原装") || line.includes("兼容屏")) {
        normalizedLines.push(`- ${stripInlineReportMarkdown(line)}`);
        continue;
      }
    }

    normalizedLines.push(line);
  }

  const collapsed = normalizedLines.join("\n").replace(/\n{3,}/g, "\n\n").trim();
  if (!collapsed) return "";

  const blocks = collapsed.split(/\n{2,}/).map((block) => block.trim()).filter(Boolean);
  const filteredBlocks = [];
  let firstHeadingSeen = false;

  for (const block of blocks) {
    if (/^##\s+/.test(block)) {
      firstHeadingSeen = true;
      filteredBlocks.push(block);
      continue;
    }

    if (!firstHeadingSeen) {
      const isMetadataOnly = block.split("\n").every((line) => /^(?:- )?(报告编号|生成时间|设备型号|设备信息|设备|系统版本|系统|日志类型|样本数量)\s*[：:]/.test(line.trim()));
      if (isMetadataOnly) {
        continue;
      }
    }

    filteredBlocks.push(block);
  }

  return filteredBlocks.join("\n\n").trim();
}

function historyItemToDiagnosis(item) {
  return {
    diagnosis_id: item.id,
    log_type: item.input_type,
    parsed_device: item.device_model || "",
    parsed_ios: item.ios_version || "",
    category: item.category || "",
    primary_suspect: item.primary_suspect || "",
    secondary_suspect: "",
    confidence: {
      score: item.confidence_score || 0,
      label: item.confidence_label || "",
      evidence_level: item.evidence_level || "",
    },
    matched_keywords: [],
    free_report: "这是历史记录中的摘要内容，打开完整报告页面可查看详细说明。",
    suggested_questions: [],
  };
}

function highlightParts(text, keywords) {
  const cleanKeywords = [...new Set((keywords || []).filter(Boolean))].sort((a, b) => b.length - a.length);
  if (!text || !cleanKeywords.length) return [{ text: text || "暂无摘要内容。", hit: false }];
  const escaped = cleanKeywords.map((item) => item.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  const regex = new RegExp(`(${escaped.join("|")})`, "gi");
  return text.split(regex).filter(Boolean).map((part) => ({
    text: part,
    hit: cleanKeywords.some((keyword) => keyword.toLowerCase() === part.toLowerCase()),
  }));
}

export default function App() {
  return (
    <Routes>
      <Route
        element={
          <Suspense fallback={<div className="admin-loading">加载中...</div>}>
            <AdminLayout />
          </Suspense>
        }
        path="/admin"
      >
        <Route element={<AdminDashboard />} index />
        <Route element={<AdminUsers />} path="users" />
        <Route element={<AdminLLMConfig />} path="llm" />
        <Route element={<AdminDiagnoses />} path="diagnoses" />
        <Route element={<AdminRules />} path="rules" />
      </Route>
      <Route element={<Shell><Home /></Shell>} path="/" />
      <Route element={<Shell><Upload /></Shell>} path="/upload" />
      <Route element={<Shell><Confirm /></Shell>} path="/confirm/:id" />
      <Route element={<Shell><Questionnaire /></Shell>} path="/questionnaire/:id" />
      <Route element={<Shell><Result /></Shell>} path="/result/:id" />
      <Route element={<Shell><Report /></Shell>} path="/report/:id" />
      <Route element={<Shell><History /></Shell>} path="/history" />
      <Route element={<Shell><Navigate to="/" replace /></Shell>} path="*" />
    </Routes>
  );
}








