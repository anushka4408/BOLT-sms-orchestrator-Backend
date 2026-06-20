# app/workers/retry_worker.py

import time
from datetime import datetime, timedelta
from app.database import SessionLocal
from app.models import SMSLog, SMSTrigger
from app.services.sms_gateway import send_sms
from app.services.salesforce_service import get_sf_client
from app.services.sync_service import SFSyncService
from app.utils.tz_utils import get_now_ist # 🔥 Using your IST utility

MAX_RETRIES = 3

def get_backoff_minutes(retry_count):
    # 0 retries -> 5m, 1 -> 15m, 2 -> 60m
    backoff_map = {0: 5, 1: 15, 2: 60}
    return backoff_map.get(retry_count, 120)

def run_resilience_cycle():
    with SessionLocal() as db:
        now = get_now_ist() # 🔥 IST Comparison
        sf_client = None
        trigger_cache = {}

        # --- 1. SMS RETRY LOGIC ---
        failed_logs = db.query(SMSLog).filter(
            SMSLog.status == "FAILED",
            SMSLog.retry_count < MAX_RETRIES
        ).all()

        if failed_logs:
            print(f"🔍 Found {len(failed_logs)} failed SMS records. Checking backoff windows...")

        for log in failed_logs:
            wait_time = get_backoff_minutes(log.retry_count)
            
            # Use IST 'now' vs IST 'last_retry_at'
            if log.last_retry_at and (now < log.last_retry_at + timedelta(minutes=wait_time)):
                print(f"  ⏳ Log {log.id} is cooling down (Level {log.retry_count}). Skipping...")
                continue

            try:
                print(f"  🚀 Retrying SMS for Log {log.id} (Attempt {log.retry_count + 1})...")
                resp = send_sms(log.phone_number, log.message_body, idempotency_key=str(log.id))
                
                log.retry_count += 1
                log.last_retry_at = get_now_ist() # 🔥 Set retry time in IST
                
                if resp["status"] == "SENT":
                    log.status = "SENT"
                    log.sync_status = "PENDING"
                    print(f"  ✅ SUCCESS: Log {log.id} sent on retry.")
                else:
                    print(f"  ❌ STILL FAILING: Log {log.id} gateway returned FAILED.")
                
                log.gateway_response = resp.get("raw_response")
            except Exception as e:
                log.retry_count += 1
                log.last_retry_at = get_now_ist()
                print(f"  🔥 EXCEPTION: Log {log.id} connection error: {e}")
            
            db.commit()

        # --- 2. SALESFORCE SYNC RECOVERY ---
        pending_syncs = db.query(SMSLog).filter(
            SMSLog.status == "SENT", 
            SMSLog.sync_status == "PENDING"
        ).limit(50).all()

        if pending_syncs:
            print(f"☁️  Found {len(pending_syncs)} pending SF syncs...")
            sf_client = get_sf_client() if not sf_client else sf_client
            for log in pending_syncs:
                try:
                    trigger = trigger_cache.get(log.trigger_id) or db.get(SMSTrigger, log.trigger_id)
                    trigger_cache[log.trigger_id] = trigger

                    # Use snapshot for context
                    record_context = log.sf_record_snapshot or {"Id": log.sf_record_id}
                    
                    # map_to_sf_payload handles the IST isoformat conversion
                    payload = SFSyncService.map_to_sf_payload(log, trigger, record_context)
                    sf_res = SFSyncService.push_to_salesforce(sf_client, payload)

                    if sf_res.get('success'):
                        log.sync_status = "SYNCED"
                        log.sf_remote_id = sf_res.get('id')
                        print(f"  ✅ SYNCED: Log {log.id} pushed to Salesforce.")
                except Exception as e:
                    print(f"  ⚠️ SYNC FAIL: Log {log.id}: {e}")
            db.commit()

def start_retry_worker():
    print(f"🔁 Resilience Worker Active at {get_now_ist().strftime('%I:%M %p')} IST")
    print("[Backoff: ON | Pulse: 10s]")
    while True:
        try:
            run_resilience_cycle()
        except Exception as e:
            print(f"Fatal Worker Error: {e}")
        time.sleep(10)

if __name__ == "__main__":
    start_retry_worker()

