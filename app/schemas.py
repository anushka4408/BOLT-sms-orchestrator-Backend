# app/schemas.py

from pydantic import BaseModel, EmailStr, validator
from typing import Optional, List
from datetime import datetime
from croniter import croniter


# =====================================================
# AUTH SCHEMAS
# =====================================================

class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class LogoutRequest(BaseModel):
    session_id: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str
    session_id: str


# =====================================================
# USER RESPONSE SCHEMA
# =====================================================

class UserResponse(BaseModel):
    id: int
    email: EmailStr
    full_name: Optional[str]
    role: str
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


# =====================================================
# TRIGGER SCHEMAS
# =====================================================

class TriggerBindingSchema(BaseModel):
    template_variable: str
    sf_field_path: str


class TriggerCreate(BaseModel):
    name: str
    sf_object: str
    soql: str
    phone_field: str
    template_id: int

    trigger_type: str
    recurrence_type: Optional[str] = None
    recurrence_field: Optional[str] = None

    schedule_cron: str
    writeback_enabled: Optional[bool] = False
    writeback_field: Optional[str] = None

    bindings: List[TriggerBindingSchema]

    # =========================================
    # SOQL VALIDATION
    # =========================================
    @validator("soql")
    def validate_soql(cls, value):
        value_upper = value.strip().upper()

        if not value_upper.startswith("SELECT"):
            raise ValueError("SOQL must start with SELECT")

        if "FROM" not in value_upper:
            raise ValueError("SOQL must contain FROM")

        forbidden_keywords = ["DELETE", "UPDATE", "INSERT"]
        for keyword in forbidden_keywords:
            if keyword in value_upper:
                raise ValueError("SOQL cannot contain destructive operations")

        return value

    # =========================================
    # CRON VALIDATION
    # =========================================
    @validator("schedule_cron")
    def validate_cron(cls, value):
        try:
            croniter(value, datetime.now())
        except Exception:
            raise ValueError("Invalid cron expression")
        return value


class TriggerResponse(BaseModel):
    id: int
    name: str
    sf_object: str
    soql: str
    phone_field: str
    template_id: int

    trigger_type: str
    recurrence_type: Optional[str]
    recurrence_field: Optional[str]

    schedule_cron: str
    is_active: bool
    writeback_enabled: bool
    writeback_field: Optional[str]

    created_at: datetime

    class Config:
        from_attributes = True

# =====================================================
# TRIGGER RUN SCHEMAS
# =====================================================

class TriggerRunResponse(BaseModel):
    id: int
    trigger_id: int
    trigger_name: Optional[str] = None
    status: str
    records_fetched: int
    sms_sent: int
    sms_failed: int
    worker_id: Optional[str]
    error_message: Optional[str]
    started_at: datetime
    completed_at: Optional[datetime]

    class Config:
        from_attributes = True

# =====================================================
# SMS LOG SCHEMAS
# =====================================================

# 1. Add a small helper schema to just return the trigger name
class TriggerSimple(BaseModel):
    id: int
    name: str

    class Config:
        from_attributes = True

class SMSLogResponse(BaseModel):
    id: int
    trigger_id: int
    trigger_run_id: Optional[int]
    sf_record_id: str
    phone_number: str
    message_body: str
    status: str
    provider_name: Optional[str]
    provider_message_id: Optional[str]
    error_reason: Optional[str]
    retry_count: int
    created_at: datetime
    # --- NEW FIELDS FOR ADMIN VIEW ---
    sf_record_snapshot: Optional[dict] = None  # To get FirstName
    gateway_response: Optional[dict] = None    # For Technical View
    sync_status: Optional[str] = "PENDING"
    sf_remote_id: Optional[str] = None
    last_retry_at: Optional[datetime] = None
    # ---------------------------------
    # 2. Add the trigger field here
    trigger: Optional[TriggerSimple] = None 

    class Config:
        from_attributes = True
# =====================================================
# TEMPLATE SCHEMAS
# =====================================================

class TemplateVariableResponse(BaseModel):
    id: int
    variable_name: str
    placeholder: str

    class Config:
        from_attributes = True


class TemplateResponse(BaseModel):
    id: int
    name: str
    body: str
    is_approved: bool
    created_by: str | None
    created_at: datetime
    variables: List[TemplateVariableResponse]

    class Config:
        from_attributes = True


class TemplateCreate(BaseModel):
    name: str
    body: str
    # Optional: if you want to store the object context at the template level
    # sf_object: Optional[str] = None