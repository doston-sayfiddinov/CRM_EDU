# Records who did what and when. Other modules call log() after every change.
from datetime import datetime

import pandas as pd

from modules import storage


def log(action, entity, entity_id, details=""):
    """Add one line to the activity log, e.g. log("ADD", "student", "S0001")."""
    df = storage.load("activity_log")
    row = {
        "log_id": storage.next_id("activity_log"),
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "action": action,
        "entity": entity,
        "entity_id": entity_id,
        "details": details,
    }
    df = pd.concat([df, pd.DataFrame([row])], ignore_index=True)
    storage.save(df, "activity_log")


def recent(limit=50):
    """Return the newest log lines first."""
    df = storage.load("activity_log")
    return df.sort_values("log_id", ascending=False).head(limit)