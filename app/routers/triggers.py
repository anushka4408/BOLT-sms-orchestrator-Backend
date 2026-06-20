# # # # # app/routers/triggers.py

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from datetime import datetime
from croniter import croniter

from app.database import get_db
from app.services.salesforce_service import execute_soql_query
from app.utils.template_engine import render_template
from app.utils.tz_utils import get_now_ist, localize_to_ist # 🔥 New Imports
from app.models import (
    SMSTrigger,
    SMSTriggerRun,
    SMSLog,
    TriggerTemplateBinding,
    SMSTemplate
)
from app.schemas import (
    TriggerCreate,
    TriggerResponse,
    TriggerRunResponse,
    SMSLogResponse
)
from app.auth import require_admin
from app.workers.orchestrator import process_trigger

router = APIRouter(prefix="/triggers", tags=["Triggers"])

# ==========================================================
# ADMIN TEST
# ==========================================================
@router.get("/secure-test")
def secure_test(current_user=Depends(require_admin)):
    return {"message": "You are an admin", "user": current_user.email}


# ==========================================================
# CREATE TRIGGER
# ==========================================================
@router.post("/", response_model=TriggerResponse)
def create_trigger(
    request: TriggerCreate,
    db: Session = Depends(get_db),
    current_user=Depends(require_admin)
):
    template = db.query(SMSTemplate).filter(SMSTemplate.id == request.template_id).first()
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")

    # Validate template variables vs bindings
    template_vars = {v.variable_name for v in template.variables}
    binding_vars = {b.template_variable for b in request.bindings}
    if template_vars != binding_vars:
        raise HTTPException(
            status_code=400,
            detail=f"Mapping mismatch. Template expects {template_vars}, got {binding_vars}"
        )

    # Validate SOQL
    soql_upper = request.soql.upper()
    if request.phone_field.upper() not in soql_upper:
        raise HTTPException(
            status_code=400,
            detail=f"Phone field '{request.phone_field}' must be present in SOQL SELECT"
        )

    for b in request.bindings:
        base_field = b.sf_field_path.split(".")[0].upper()
        if base_field not in soql_upper:
            raise HTTPException(
                status_code=400,
                detail=f"Mapped field '{b.sf_field_path}' must be present in SOQL SELECT"
            )

    # ==========================================================
    # 🔥 IST CRON VALIDATION
    # ==========================================================
    try:
        now_ist = get_now_ist()
        cron = croniter(request.schedule_cron, now_ist)
        # Calculate next run relative to IST "now"
        next_run = localize_to_ist(cron.get_next(datetime))
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid cron expression")

    try:
        trigger = SMSTrigger(
            **request.dict(exclude={"bindings"}),
            created_by=current_user.id,
            next_run_at=next_run
        )
        db.add(trigger)
        db.flush()

        for b in request.bindings:
            db.add(TriggerTemplateBinding(trigger_id=trigger.id, **b.dict()))

        db.commit()
        db.refresh(trigger)
        return trigger

    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))


# ==========================================================
# GET ALL TRIGGERS
# ==========================================================
@router.get("/", response_model=list[TriggerResponse])
def get_triggers(db: Session = Depends(get_db), current_user=Depends(require_admin)):
    return db.query(SMSTrigger).all()


# ==========================================================
# GET SINGLE TRIGGER
# ==========================================================
@router.get("/{trigger_id}", response_model=TriggerResponse)
def get_trigger(trigger_id: int, db: Session = Depends(get_db), current_user=Depends(require_admin)):
    trigger = db.query(SMSTrigger).filter(SMSTrigger.id == trigger_id).first()
    if not trigger:
        raise HTTPException(status_code=404, detail="Trigger not found")
    return trigger


# ==========================================================
# TOGGLE TRIGGER
# ==========================================================
@router.patch("/{trigger_id}/toggle")
def toggle_trigger(trigger_id: int, db: Session = Depends(get_db), current_user=Depends(require_admin)):
    trigger = db.query(SMSTrigger).filter(SMSTrigger.id == trigger_id).first()
    if not trigger:
        raise HTTPException(status_code=404, detail="Trigger not found")

    trigger.is_active = not trigger.is_active
    db.commit()
    return {"message": "Trigger status updated", "is_active": trigger.is_active}


# ==========================================================
# DELETE TRIGGER
# ==========================================================
@router.delete("/{trigger_id}")
def delete_trigger(trigger_id: int, db: Session = Depends(get_db), current_user=Depends(require_admin)):
    trigger = db.query(SMSTrigger).filter(SMSTrigger.id == trigger_id).first()
    if not trigger:
        raise HTTPException(status_code=404, detail="Trigger not found")
    db.delete(trigger)
    db.commit()
    return {"message": "Trigger deleted"}


# ==========================================================
# RUNS & LOGS
# ==========================================================
@router.get("/{trigger_id}/runs", response_model=list[TriggerRunResponse])
def get_trigger_runs(trigger_id: int, db: Session = Depends(get_db), current_user=Depends(require_admin)):
    return db.query(SMSTriggerRun).filter(SMSTriggerRun.trigger_id == trigger_id).order_by(SMSTriggerRun.started_at.desc()).all()


@router.get("/{trigger_id}/logs", response_model=list[SMSLogResponse])
def get_trigger_logs(trigger_id: int, db: Session = Depends(get_db), current_user=Depends(require_admin)):
    return db.query(SMSLog).filter(SMSLog.trigger_id == trigger_id).order_by(SMSLog.created_at.desc()).all()


# ==========================================================
# TEST RUN (PREVIEW)
# ==========================================================
@router.post("/{trigger_id}/test-run")
def test_run_trigger(trigger_id: int, db: Session = Depends(get_db), current_user=Depends(require_admin)):
    trigger = db.query(SMSTrigger).filter(SMSTrigger.id == trigger_id).first()
    if not trigger:
        raise HTTPException(status_code=404, detail="Trigger not found")

    records = execute_soql_query(trigger.soql)
    preview = []

    for r in records[:5]:
        try:
            rendered = render_template(trigger.template.body, r, trigger.bindings)
            preview.append({
                "sf_id": r.get("Id"),
                "phone": r.get(trigger.phone_field),
                "rendered_message": rendered
            })
        except Exception as e:
            preview.append({"sf_id": r.get("Id"), "error": str(e)})

    return {"records_fetched": len(records), "preview": preview}


# ==========================================================
# MANUAL RUN
# ==========================================================
@router.post("/{trigger_id}/run-now")
def run_trigger_now(trigger_id: int, db: Session = Depends(get_db), current_user=Depends(require_admin)):
    trigger = db.query(SMSTrigger).filter(SMSTrigger.id == trigger_id).first()
    if not trigger:
        raise HTTPException(status_code=404, detail="Trigger not found")

    if not trigger.is_active:
        raise HTTPException(status_code=400, detail="Trigger is not active")

    process_trigger(trigger_id)
    return {"message": "Trigger executed"}
