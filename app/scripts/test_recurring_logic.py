import sys
from datetime import datetime, timezone, timedelta

# Add current directory to path for imports
sys.path.append(".") 

from app.database import SessionLocal
from app.models import SMSLog, SMSTrigger

def bypass_recurring_cooldown(trigger_id: int):
    db = SessionLocal()
    try:
        print(f"--- Resetting Schedule for Trigger {trigger_id} ---")
        
        # 1. Backdate existing logs (if any)
        logs = db.query(SMSLog).filter(
            SMSLog.trigger_id == trigger_id,
            SMSLog.status == "SENT"
        ).all()

        if logs:
            fake_past_time = datetime.now(timezone.utc) - timedelta(hours=2)
            for log in logs:
                log.created_at = fake_past_time
            print(f"✅ Backdated {len(logs)} existing logs.")
        else:
            print("ℹ️ No existing logs to backdate (First run).")

        # 2. FORCE the trigger to be "Due" right now
        trigger = db.query(SMSTrigger).filter(SMSTrigger.id == trigger_id).first()
        if trigger:
            # Set it to 1 minute ago to ensure the worker sees it as 'overdue'
            trigger.next_run_at = datetime.now(timezone.utc) - timedelta(minutes=1)
            db.commit()
            print(f"✅ Trigger {trigger_id} next_run_at has been reset to NOW.")
            print("🕒 Watch your worker terminal; it should fire in ~15 seconds!")
        else:
            print(f"❌ Trigger {trigger_id} not found in database.")

    except Exception as e:
        print(f"❌ Error: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    bypass_recurring_cooldown(trigger_id=12)