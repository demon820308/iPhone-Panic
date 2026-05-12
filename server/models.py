"""Pydantic request and response models for the FastAPI backend."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: dict[str, Any] | None = None


class ErrorResponse(BaseModel):
    error: ErrorDetail


class ConfidencePayload(BaseModel):
    score: int
    label: str
    evidence_level: str


class DiagnoseRequest(BaseModel):
    raw_text: str = Field(..., description="Raw panic log text")
    device_model: str | None = None
    ios_version: str | None = None


class QuestionnaireRequest(BaseModel):
    answers: dict[str, Any] = Field(default_factory=dict)


class FeedbackRequest(BaseModel):
    actual_result: str = Field(..., min_length=1)
    recurrence: bool | None = None
    technician_notes: str | None = None


class DiagnoseResponse(BaseModel):
    diagnosis_id: str
    log_type: str
    parsed_device: str
    parsed_ios: str
    category: str
    primary_suspect: str
    secondary_suspect: str
    confidence: ConfidencePayload
    matched_keywords: list[str]
    matched_rule_id: str
    free_report: str
    need_questionnaire: bool
    suggested_questions: list[str]
    has_conflict: bool
    ocr_text: str | None = None
    ocr_confidence: float | None = None
    ocr_warnings: list[str] = Field(default_factory=list)
    ai_fallback_used: bool = False
    ai_report_used: bool = False


class OCRJobDiagnosisResponse(DiagnoseResponse):
    pass


class OCRJobResponse(BaseModel):
    job_id: str
    status: str
    stage: str
    progress: int = 0
    message: str = ""
    error: str | None = None
    diagnosis_id: str | None = None
    diagnosis: DiagnoseResponse | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


class ReportResponse(BaseModel):
    diagnosis_id: str
    report: str


class FeedbackResponse(BaseModel):
    status: str
    feedback_id: str


class HistoryItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    created_at: datetime
    input_type: str
    device_model: str | None = None
    ios_version: str | None = None
    category: str
    primary_suspect: str
    confidence_score: int
    confidence_label: str
    evidence_level: str


class HistoryResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[HistoryItem]


class LLMSettingsRequest(BaseModel):
    provider: str = Field(..., description="deepseek | openai | qwen | custom")
    api_key: str = Field(..., min_length=1)
    model: str = Field(..., min_length=1)
    base_url: str = ""
    enabled: bool = True


class LLMSettingsResponse(BaseModel):
    provider: str
    model: str
    base_url: str
    enabled: bool
    api_key_masked: str


class TavilySettingsRequest(BaseModel):
    api_key: str = Field(..., min_length=1)
    enabled: bool = True


class TavilySettingsResponse(BaseModel):
    enabled: bool
    api_key_masked: str


# ---------------------------------------------------------------------------
# Auth / Membership models
# ---------------------------------------------------------------------------


class SendCodeRequest(BaseModel):
    phone: str = Field(..., pattern=r"^1[3-9]\d{9}$", description="11-digit Chinese mobile number")


class LoginRequest(BaseModel):
    phone: str = Field(..., pattern=r"^1[3-9]\d{9}$")
    code: str = Field(..., min_length=6, max_length=6, pattern=r"^\d{6}$")


class UserResponse(BaseModel):
    id: str
    phone: str  # masked: 138****8000
    nickname: str
    avatar_url: str
    role: str
    vip_expires_at: datetime | None = None
    daily_remaining: int = 0


class LoginResponse(BaseModel):
    token: str
    user: UserResponse


class UpdateProfileRequest(BaseModel):
    nickname: str | None = Field(None, max_length=50)
    avatar_url: str | None = Field(None, max_length=500)


# ---------------------------------------------------------------------------
# Admin models
# ---------------------------------------------------------------------------


class AdminDashboardResponse(BaseModel):
    today_diagnoses: int
    total_diagnoses: int
    total_users: int
    vip_users: int
    today_ai_calls: int
    trend: list[dict[str, Any]]
    categories: list[dict[str, Any]]
    top_rules: list[dict[str, Any]]
    conversion: dict[str, Any]
    warnings: list[str] = Field(default_factory=list)


class AdminUserItem(BaseModel):
    id: str
    phone: str
    role: str
    created_at: str
    vip_expires_at: str | None = None
    diagnosis_count: int = 0


class AdminUsersResponse(BaseModel):
    total: int
    items: list[AdminUserItem]


class AdminUpdateUserRequest(BaseModel):
    role: str | None = None
    vip_expires_at: str | None = None


class AdminSettingsResponse(BaseModel):
    llm_enabled: bool
    llm_provider: str
    llm_api_key: str
    llm_model: str
    llm_base_url: str
    api_key_masked: str


class AdminUpdateSettingsRequest(BaseModel):
    llm_enabled: bool | None = None
    llm_provider: str | None = None
    llm_api_key: str | None = None
    llm_model: str | None = None
    llm_base_url: str | None = None


class AdminTestLLMResponse(BaseModel):
    success: bool
    response: str | None = None
    latency_ms: int | None = None
    error: str | None = None


class AdminDiagnosisItem(BaseModel):
    id: str
    created_at: str
    user_phone: str = ""
    device_model: str | None = None
    ios_version: str | None = None
    category: str | None = None
    primary_suspect: str | None = None
    confidence_score: int | None = None
    ai_fallback_used: bool = False
    ai_report_used: bool = False
    is_paid: bool = False
    raw_input: str | None = None
    matched_rules: list[str] = Field(default_factory=list)
    report_free: str | None = None
    report_full: str | None = None


class AdminDiagnosesResponse(BaseModel):
    total: int
    items: list[AdminDiagnosisItem]


class AdminRuleItem(BaseModel):
    rule_id: str
    name: str
    priority: str | int | None = None
    category: str | None = None
    status: str = "Active"
    primary_suspect: str | None = None
    keywords: list[str] = Field(default_factory=list)


class AdminRulesResponse(BaseModel):
    items: list[AdminRuleItem]


class AdminUpdateRuleRequest(BaseModel):
    status: str
