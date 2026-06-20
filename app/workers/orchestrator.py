import time
import uuid
from datetime import datetime, timedelta
from sqlalchemy.orm import Session, selectinload
from croniter import croniter

from app.database import SessionLocal
from app.models import SMSTrigger, SMSTriggerRun, SMSLog
from app.services.salesforce_service import execute_soql_query, get_sf_client
from app.utils.template_engine import render_template
from app.services.sms_gateway import send_sms
from app.services.sync_service import SFSyncService
from app.utils.tz_utils import get_now_ist, localize_to_ist 

def get_recurring_cooldown(trigger: SMSTrigger) -> timedelta:
    """Calculates cooldown window based on IST time."""
    now = get_now_ist()
    cron = croniter(trigger.schedule_cron, now)
    next_run = localize_to_ist(cron.get_next(datetime))
    delta = next_run - now
    
    if delta.days >= 25: return timedelta(days=23)
    elif delta.days >= 6: return timedelta(days=6)
    elif delta.days >= 1: return timedelta(hours=20)
    else: return timedelta(hours=1)

def already_processed(db: Session, trigger: SMSTrigger, sf_record_id: str) -> bool:
    """Checks local logs to prevent duplicate sends."""
    query = db.query(SMSLog).filter(
        SMSLog.trigger_id == trigger.id,
        SMSLog.sf_record_id == sf_record_id,
        SMSLog.status == "SENT"
    )
    
    if trigger.trigger_type == "RECURRING":
        cooldown = get_recurring_cooldown(trigger)
        limit = get_now_ist() - cooldown
        query = query.filter(SMSLog.created_at > limit)
    
    exists = query.first() is not None
    if exists:
        print(f"    ⏭️  Skip {sf_record_id}: Already processed/Cooldown active.")
    return exists

def process_record_with_acid(db: Session, sf_client, trigger, record, phone, message, run_id):
    """ACID logic for reliable delivery and tracking."""
    sf_id = record.get('Id')
    try:
        log = SMSLog(
            trigger_id=trigger.id,
            trigger_run_id=run_id,
            sf_record_id=sf_id,
            sf_record_snapshot=record,
            phone_number=phone,
            message_body=message,
            status="QUEUED", 
            sync_status="PENDING",
            created_at=get_now_ist()
        )
        db.add(log)
        db.flush() 

        print(f"    📨 Sending SMS to {phone} (Log ID: {log.id})...")
        gateway_resp = send_sms(phone, message, idempotency_key=str(log.id))
        
        log.status = gateway_resp["status"]
        log.provider_name = gateway_resp.get("provider")
        log.provider_message_id = gateway_resp.get("provider_message_id")
        log.gateway_response = gateway_resp.get("raw_response")
        
        db.commit() 
        print(f"    💾 Local Log Finalized: Status {log.status}")

    except Exception as e:
        db.rollback()
        print(f"    ❌ ACID Error for {sf_id}: {e}")
        return False

    if log.status == "SENT":
        try:
            print(f"    ☁️  Syncing to Salesforce...")
            payload = SFSyncService.map_to_sf_payload(log, trigger, record)
            sf_res = SFSyncService.push_to_salesforce(sf_client, payload)
            
            if sf_res.get('success'):
                log.sync_status = "SYNCED"
                log.sf_remote_id = sf_res.get('id')
                db.commit()
                print(f"    ✅ SF Sync Complete: Remote ID {log.sf_remote_id}")
            else:
                print(f"    ⚠️  SF Validation Error: {sf_res.get('errors')}")
        except Exception as e:
            print(f"    ☁️  SF Connectivity Error (Retry worker will handle): {e}")
    
    return log.status == "SENT"

def process_trigger(trigger_id: int):
    """Executes a specific trigger and rotates the schedule."""
    sf_client = get_sf_client()

    with SessionLocal() as db:
        try:
            trigger = db.query(SMSTrigger).options(selectinload(SMSTrigger.template))\
                .filter(SMSTrigger.id == trigger_id).with_for_update().first()
            
            if not trigger or trigger.is_running:
                return
            
            print(f"\n" + "="*60)
            print(f"🛠️  PROCESSING TRIGGER: {trigger.id} | {trigger.name}")
            print(f"⏰ Start Time: {get_now_ist().strftime('%Y-%m-%d %H:%M:%S')} IST")
            print("="*60)

            # IMMEDIATE ROTATION: Update schedule before processing records
            now_ist = get_now_ist()
            cron = croniter(trigger.schedule_cron, now_ist + timedelta(seconds=1))
            trigger.next_run_at = localize_to_ist(cron.get_next(datetime))
            trigger.is_running = True
            
            run = SMSTriggerRun(
                trigger_id=trigger.id, status="RUNNING", worker_id=str(uuid.uuid4()), 
                started_at=now_ist, sms_sent=0, sms_failed=0, records_fetched=0
            )
            db.add(run)
            db.commit() 
            db.refresh(run)

            print(f"🔍 SOQL Query: {trigger.sf_object}")
            batches = execute_soql_query(trigger.soql)
            
            if isinstance(batches, list) and len(batches) > 0 and not isinstance(batches[0], list):
                batches = [batches]

            for batch in batches:
                if not batch: continue
                run.records_fetched += len(batch)
                print(f"📊 Batch retrieved: {len(batch)} records.")
                db.commit()

                for record in batch:
                    sf_id = record.get("Id")
                    if not sf_id or already_processed(db, trigger, sf_id):
                        continue

                    phone = record.get(trigger.phone_field)
                    try:
                        message = render_template(trigger.template.body, record, trigger.bindings)
                        if process_record_with_acid(db, sf_client, trigger, record, phone, message, run.id):
                            run.sms_sent += 1
                        else:
                            run.sms_failed += 1
                        db.commit()
                    except Exception as e:
                        print(f"    ❌ Template/Process Error for {sf_id}: {e}")
                        run.sms_failed += 1
                        db.commit()

            run.status = "COMPLETED"
            run.completed_at = get_now_ist()
            db.commit()
            print(f"\n✅ FINISHED TRIGGER {trigger_id}")
            print(f"📈 Sent: {run.sms_sent} | Failed: {run.sms_failed} | Next Run: {trigger.next_run_at}")
            print("="*60 + "\n")

        except Exception as e:
            if 'db' in locals(): db.rollback()
            print(f"🔥 CRITICAL FAILURE in Trigger {trigger_id}: {e}")
        finally:
            with SessionLocal() as final_db:
                final_db.query(SMSTrigger).filter(SMSTrigger.id == trigger_id).update({"is_running": False})
                final_db.commit()

def start_worker():
    """Main Polling Loop with Console Heartbeat."""
    print(f"🚀 SMS Orchestrator Initialized at {get_now_ist().strftime('%Y-%m-%d %H:%M:%S')} IST")
    print("Monitoring for active triggers...")
    
    while True:
        with SessionLocal() as db:
            try:
                now = get_now_ist()
                target = db.query(SMSTrigger.id).filter(
                    SMSTrigger.is_active == True,
                    SMSTrigger.is_running == False,
                    (SMSTrigger.next_run_at <= now) | (SMSTrigger.next_run_at == None)
                ).order_by(SMSTrigger.next_run_at.asc()).first()

                if target:
                    process_trigger(target[0])
                else:
                    # Prints a dot every 10s to show the worker is alive
                    print(".", end="", flush=True)
                    time.sleep(10)
                    
            except Exception as e:
                print(f"\n❌ Polling Error: {e}")
                time.sleep(15)

