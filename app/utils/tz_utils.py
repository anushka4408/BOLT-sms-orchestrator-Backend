# models
# DB

from datetime import datetime
import pytz

IST = pytz.timezone('Asia/Kolkata')

def get_now_ist():
    """Returns the current localized IST datetime."""
    return datetime.now(IST)

def localize_to_ist(dt: datetime):
    """Ensures a naive datetime is localized to IST."""
    if dt.tzinfo is None:
        return IST.localize(dt)
    return dt.astimezone(IST)
