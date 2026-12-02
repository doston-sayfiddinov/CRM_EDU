# The ONLY file that reads or writes CRM CSV files.
# Everything is read as text, so IDs like "S0001" never lose their zeros.
# Convert numbers (fee, amounts) where you need them, e.g. pd.to_numeric(...).
import os

import pandas as pd

from modules import config
from modules.schema import TABLES


# Tables already read, so one screen does not parse the same file many times.
# A file is read again as soon as its size or modification time changes.
_cache = {}

# The activity log remembers IDs, so a deleted record's ID is never given out again.
LOGGED_AS = {"students": "student", "courses": "course", "enrollments": "enrollment",
             "attendance": "attendance", "payments": "payment"}


def _path(name):
    return config.CRM_DIR / TABLES[name]["file"]


def load(name):
    """Return a table as a DataFrame. Creates an empty file if missing."""
    columns = TABLES[name]["columns"]
    path = _path(name)
    if not path.exists():
        empty = pd.DataFrame(columns=columns)
        save(empty, name)
        return empty
    info = path.stat()
    version = (info.st_mtime_ns, info.st_size)
    cached = _cache.get(path)
    if cached is None or cached[0] != version:
        # keep words such as "None" or "NA" as text, not as missing values
        df = pd.read_csv(path, dtype=str, keep_default_na=False)
        for col in columns:           # add any column that is missing
            if col not in df.columns:
                df[col] = ""
        cached = _cache[path] = (version, df[columns])
    return cached[1].copy()           # callers may change their copy freely


def save(df, name):
    """Write a table safely: write a temp file first, then swap it in."""
    config.CRM_DIR.mkdir(parents=True, exist_ok=True)
    path = _path(name)
    temp = path.with_suffix(".tmp")
    df.to_csv(temp, index=False)
    os.replace(temp, path)            # a crash can no longer leave half a file
    _cache.pop(path, None)


def next_id(name):
    """Return the next free ID, e.g. S0001, S0002 ..."""
    cfg = TABLES[name]
    prefix = cfg["prefix"]
    used = list(load(name)[cfg["id_col"]])
    if name in LOGGED_AS:
        log = load("activity_log")
        used += list(log[log["entity"] == LOGGED_AS[name]]["entity_id"])
    numbers = []
    for value in used:
        tail = value[len(prefix):]
        if value.startswith(prefix) and tail.isdigit():
            numbers.append(int(tail))
    number = max(numbers) + 1 if numbers else 1
    return prefix + str(number).zfill(cfg["width"])