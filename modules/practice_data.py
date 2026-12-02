"""Practice data with typical problems, made for the weekly cleaning notebooks.

It starts from the synthetic dataset in data/sample/ and adds missing values,
repeated rows and inconsistent spellings on purpose, so cleaning can be shown.
The clean records themselves are never changed.

    python -m modules.practice_data
"""
import random

import pandas as pd

from modules import config

PRACTICE_DIR = config.DATA_DIR / "practice"


def _read(name):
    return pd.read_csv(config.SAMPLE_DIR / (name + ".csv"), dtype=str).fillna("")


def messy_students(rng, students):
    """Missing city and birth date, messy spellings, short gender codes, duplicates."""
    rows = students.to_dict("records")
    picks = rng.sample(range(len(rows)), 320)
    for i in picks[:70]:
        rows[i]["city"] = " "
    for i in picks[70:120]:
        rows[i]["birth_date"] = ""
    for i in picks[120:220]:
        city = rows[i]["city"]
        rows[i]["city"] = rng.choice([city.lower(), city.upper(), "  " + city + " "])
    for i in picks[220:320]:
        rows[i]["gender"] = rows[i]["gender"][0]
    rows += [dict(rows[i]) for i in rng.sample(range(len(rows)), 30)]
    rng.shuffle(rows)
    return pd.DataFrame(rows, columns=students.columns)


def daily_attendance(rng, attendance, courses):
    """Students present per day in each department, with some days not reported."""
    joined = attendance.merge(courses[["course_id", "category"]], on="course_id")
    came = joined[joined["status"] != "Absent"]
    last_days = sorted(joined["date"].unique())[-45:]
    table = pd.crosstab(came["date"], came["category"]).reindex(last_days, fill_value=0)
    table = table.astype(float)
    for column in table.columns:
        for day in rng.sample(last_days[1:-1], 6):
            table.loc[day, column] = float("nan")
    table.index.name = "date"
    return table.reset_index()


def export(folder=None, seed=13):
    folder = folder or PRACTICE_DIR
    folder.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    students, courses = _read("students"), _read("courses")
    attendance = _read("attendance")
    files = {"students_raw": messy_students(rng, students),
             "daily_attendance": daily_attendance(rng, attendance, courses)}
    # three monthly files, to practise joining files together
    months = sorted(attendance["date"].str[:7].unique())[-3:]
    for number, month in enumerate(months, start=1):
        files["attendance_part%d" % number] = attendance[
            attendance["date"].str.startswith(month)]
    for name, df in files.items():
        df.to_csv(folder / (name + ".csv"), index=False)
    (folder / "README.md").write_text(
        "# Practice data\n\nMade by `python -m modules.practice_data` from `data/sample/`. "
        "Problems are added on purpose to show data cleaning.\n\n"
        "| File | Rows | What it is for |\n| --- | ---: | --- |\n"
        + "".join("| {}.csv | {:,} | {} |\n".format(
            name, len(df),
            "Student list with missing values, duplicates and messy labels"
            if name == "students_raw" else
            "Daily present counts per department with gaps"
            if name == "daily_attendance" else
            "One month of attendance, to concatenate") for name, df in files.items()),
        encoding="utf-8")
    return {name: df.shape for name, df in files.items()}


if __name__ == "__main__":
    for name, shape in export().items():
        print("data/practice/{}.csv: {} rows, {} columns".format(name, *shape))
