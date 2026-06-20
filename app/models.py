# app/models.py
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy import (
    Column, BigInteger, String, Text, Boolean,
    ForeignKey, Integer, CheckConstraint
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from sqlalchemy.types import TIMESTAMP

from app.database import Base

# ==========================================================
# 1️⃣ Users
# ==========================================================

class AppUser(Base):
    __tablename__ = "app_users"

    id = Column(BigInteger, primary_key=True, index=True)
    email = Column(String(255), unique=True, nullable=False)
    full_name = Column(String(255))
    password_hash = Column(String(255), nullable=False)
    role = Column(String(30), nullable=False)  # ADMIN / VIEWER
    is_active = Column(Boolean, default=True)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())

    sessions = relationship(
        "UserSession",
        back_populates="user",
        cascade="all, delete-orphan"
    )

    triggers = relationship("SMSTrigger", back_populates="creator")


class UserSession(Base):
    __tablename__ = "user_sessions"

    id = Column(BigInteger, primary_key=True)
    user_id = Column(BigInteger, ForeignKey("app_users.id", ondelete="CASCADE"), nullable=False)
    session_id = Column(String(255), unique=True, nullable=False)
    login_at = Column(TIMESTAMP(timezone=True), server_default=func.now())
    logout_at = Column(TIMESTAMP(timezone=True))
    ip_address = Column(String(50))
    user_agent = Column(Text)

    user = relationship("AppUser", back_populates="sessions")


# ==========================================================
# 2️⃣ Templates
# ==========================================================

class SMSTemplate(Base):
    __tablename__ = "sms_templates"

    id = Column(BigInteger, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    body = Column(Text, nullable=False)
    is_approved = Column(Boolean, default=True)
    created_by = Column(String(100))
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())

    variables = relationship(
        "SMSTemplateVariable",
        back_populates="template",
        cascade="all, delete-orphan"
    )

    triggers = relationship("SMSTrigger", back_populates="template")


class SMSTemplateVariable(Base):
    __tablename__ = "sms_template_variables"

    id = Column(BigInteger, primary_key=True)
    template_id = Column(BigInteger, ForeignKey("sms_templates.id", ondelete="CASCADE"))
    variable_name = Column(String(100), nullable=False)
    placeholder = Column(String(120), nullable=False)

    template = relationship("SMSTemplate", back_populates="variables")


# ==========================================================
# 3️⃣ Triggers
# ==========================================================

class SMSTrigger(Base):
    __tablename__ = "sms_triggers"

    id = Column(BigInteger, primary_key=True, index=True)
    name = Column(String(255), nullable=False)

    sf_object = Column(String(100), nullable=False)
    soql = Column(Text, nullable=False)
    phone_field = Column(String(255), nullable=False)

    template_id = Column(BigInteger, ForeignKey("sms_templates.id", ondelete="RESTRICT"))

    trigger_type = Column(String(30), nullable=False)  # STATE_BASED / RECURRING
    recurrence_type = Column(String(30))               # DAILY / WEEKLY / MONTHLY / YEARLY
    recurrence_field = Column(String(100))

    schedule_cron = Column(String(50), nullable=False)
    next_run_at = Column(TIMESTAMP(timezone=True))     # Calculated as IST in routers/workers
    is_active = Column(Boolean, default=True)
    is_running = Column(Boolean, default=False)

    writeback_enabled = Column(Boolean, default=False)
    writeback_field = Column(String(255))

    created_by = Column(BigInteger, ForeignKey("app_users.id"))
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at = Column(TIMESTAMP(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        CheckConstraint(
            "(trigger_type = 'STATE_BASED' AND recurrence_type IS NULL) OR "
            "(trigger_type = 'RECURRING' AND recurrence_type IS NOT NULL AND recurrence_field IS NOT NULL)",
            name="chk_recurrence_required"
        ),
    )

    # Relationships
    template = relationship("SMSTemplate", back_populates="triggers")

    bindings = relationship(
        "TriggerTemplateBinding",
        back_populates="trigger",
        cascade="all, delete-orphan"
    )

    runs = relationship(
        "SMSTriggerRun",
        back_populates="trigger",
        cascade="all, delete-orphan"
    )

    logs = relationship("SMSLog", back_populates="trigger")
    creator = relationship("AppUser", back_populates="triggers")


# ==========================================================
# 4️⃣ Trigger ↔ Template Bindings
# ==========================================================

class TriggerTemplateBinding(Base):
    __tablename__ = "trigger_template_bindings"

    id = Column(BigInteger, primary_key=True)
    trigger_id = Column(BigInteger, ForeignKey("sms_triggers.id", ondelete="CASCADE"))
    template_variable = Column(String(100), nullable=False)
    sf_field_path = Column(String(255), nullable=False)

    trigger = relationship("SMSTrigger", back_populates="bindings")


# ==========================================================
# 5️⃣ Trigger Runs
# ==========================================================

class SMSTriggerRun(Base):
    __tablename__ = "sms_trigger_runs"

    id = Column(BigInteger, primary_key=True)
    trigger_id = Column(BigInteger, ForeignKey("sms_triggers.id", ondelete="CASCADE"))

    status = Column(String(30), default="RUNNING")
    records_fetched = Column(Integer, default=0)
    sms_sent = Column(Integer, default=0)
    sms_failed = Column(Integer, default=0)

    worker_id = Column(String(100))
    error_message = Column(Text)

    started_at = Column(TIMESTAMP(timezone=True), server_default=func.now())
    completed_at = Column(TIMESTAMP(timezone=True))

    trigger = relationship("SMSTrigger", back_populates="runs")
    logs = relationship("SMSLog", back_populates="trigger_run")


# ==========================================================
# 6️⃣ SMS Logs (ACID / IST Compliant)
# ==========================================================

class SMSLog(Base):
    __tablename__ = "sms_logs"

    id = Column(BigInteger, primary_key=True)
    trigger_id = Column(BigInteger, ForeignKey("sms_triggers.id"))
    trigger_run_id = Column(BigInteger, ForeignKey("sms_trigger_runs.id", ondelete="SET NULL"))

    sf_record_id = Column(String(50), nullable=False)
    sf_record_snapshot = Column(JSONB, nullable=True)
    phone_number = Column(String(30), nullable=False)
    message_body = Column(Text, nullable=False)

    status = Column(String(20), nullable=False)          # SENT / FAILED / QUEUED
    provider_name = Column(String(50))                   # e.g. twilio / gupshup
    provider_message_id = Column(String(255))
    gateway_response = Column(JSONB)                     # Raw response from provider
    error_reason = Column(Text)
    
    retry_count = Column(Integer, default=0)
    last_retry_at = Column(TIMESTAMP(timezone=True))     # Used for IST backoff logic
    
    sync_status = Column(String(20), default="PENDING")  # PENDING / SYNCED / FAILED
    sf_remote_id = Column(String(50))                    # The ID returned by Salesforce (hffc_SMS_History__c)
    
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())

    trigger = relationship("SMSTrigger", back_populates="logs")
    trigger_run = relationship("SMSTriggerRun", back_populates="logs")


# ==========================================================
# 7️⃣ Salesforce Token Cache
# ==========================================================

class SalesforceToken(Base):
    __tablename__ = "salesforce_tokens"

    id = Column(BigInteger, primary_key=True)
    org_id = Column(String(100), unique=True, nullable=False)
    access_token = Column(Text, nullable=False)
    expires_at = Column(TIMESTAMP(timezone=True), nullable=False)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())