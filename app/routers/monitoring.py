from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from datetime import date
from sqlalchemy import func, case
from sqlalchemy.orm import joinedload
from app.database import get_db
from app.models import SMSTriggerRun, SMSLog, SMSTrigger
from app.schemas import TriggerRunResponse, SMSLogResponse
from app.auth import require_admin

router = APIRouter(prefix="/monitoring", tags=["Monitoring"])

# ==========================================================
# FETCH ALL RUNS (With Pagination for Lazy Loading)
# ==========================================================
@router.get("/runs")
def get_all_runs(
    limit: int = Query(50, le=200),
    offset: int = Query(0, ge=0),
    status: str | None = Query(None),
    db: Session = Depends(get_db),
    current_user=Depends(require_admin)
):
    """
    Returns a paginated list of runs and the total count.
    Uses ._asdict() to fix the FastAPI serialization 500 error.
    """
    # Base query with label for trigger name
    query = (
        db.query(
            SMSTriggerRun.id,
            SMSTriggerRun.trigger_id,
            SMSTriggerRun.status,
            SMSTriggerRun.records_fetched,
            SMSTriggerRun.sms_sent,
            SMSTriggerRun.sms_failed,
            SMSTriggerRun.worker_id,
            SMSTriggerRun.error_message,
            SMSTriggerRun.started_at,
            SMSTriggerRun.completed_at,
            func.coalesce(SMSTrigger.name, "Deleted Trigger").label("trigger_name") 
        )
        .outerjoin(SMSTrigger, SMSTriggerRun.trigger_id == SMSTrigger.id)
    )

    # Apply filters if provided
    if status and status != "all":
        query = query.filter(SMSTriggerRun.status == status.upper())

    # Get total count for frontend pagination math
    total_count = query.count()

    # Execute paginated query
    runs = (
        query.order_by(SMSTriggerRun.started_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )

    # ✅ THE FIX: Convert SQLAlchemy Row objects to dictionaries
    # This prevents the "TypeError: cannot convert dictionary update sequence" error
    items = [run._asdict() for run in runs]

    return {
        "items": items,
        "total": total_count,
        "limit": limit,
        "offset": offset
    }

# ==========================================================
# FETCH ALL LOGS (With Filters)
# ==========================================================
@router.get("/logs", response_model=list[SMSLogResponse])
def get_all_logs(
    db: Session = Depends(get_db),
    current_user=Depends(require_admin),
    trigger_id: int | None = Query(None),
    status: str | None = Query(None),
    limit: int = Query(100, le=500),
    offset: int = Query(0, ge=0),
):
    # Eagerly load trigger to avoid N+1 queries
    query = db.query(SMSLog).options(joinedload(SMSLog.trigger))

    if trigger_id:
        query = query.filter(SMSLog.trigger_id == trigger_id)

    if status and status != "all":
        query = query.filter(SMSLog.status == status.upper())

    return (
        query.order_by(SMSLog.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )

# ==========================================================
# SYSTEM SUMMARY (Dashboard KPIs)
# ==========================================================
@router.get("/summary")
def monitoring_summary(
    db: Session = Depends(get_db),
    current_user=Depends(require_admin)
):
    today = date.today()

    # 1. Aggregate Trigger Run Statuses
    run_stats = db.query(
        func.count(SMSTriggerRun.id).label("total_runs"),
        func.sum(case((SMSTriggerRun.status == 'COMPLETED', 1), else_=0)).label("completed"),
        func.sum(case((SMSTriggerRun.status == 'RUNNING', 1), else_=0)).label("running"),
        func.sum(case((SMSTriggerRun.status == 'FAILED', 1), else_=0)).label("failed")
    ).first()

    # 2. Aggregate SMS Log Statuses
    sms_stats = db.query(
        func.count(SMSLog.id).label("total_sms"),
        func.sum(case((SMSLog.status == 'FAILED', 1), else_=0)).label("failed_sms"),
        func.sum(case((func.date(SMSLog.created_at) == today, 1), else_=0)).label("sms_today")
    ).first()

    return {
        "total_runs": int(run_stats.total_runs or 0),
        "completed_runs": int(run_stats.completed or 0),
        "running_runs": int(run_stats.running or 0),
        "failed_runs": int(run_stats.failed or 0),
        
        "total_sms": int(sms_stats.total_sms or 0),
        "failed_sms": int(sms_stats.failed_sms or 0),
        "sms_sent_today": int(sms_stats.sms_today or 0)
    }