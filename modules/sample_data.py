"""Synthetic dataset for one education center. Every name and contact is made up.

generate() builds the tables in memory, load() puts them into an EMPTY CRM (it
never overwrites records) and export() writes a CSV copy to data/sample/.

    python -m modules.sample_data           # rewrite data/sample/
    python -m modules.sample_data --load    # also fill an empty CRM
"""
import random
import sys
from datetime import date, datetime, timedelta

import pandas as pd

from modules import config, reports, storage
from modules.schema import RECORD_TABLES, TABLES
from modules.validation import ValidationError

STUDENTS = 1500
ACTIVE_SESSIONS_WEEKS = 8          # attendance history of running courses
PAST_SESSIONS = 10                 # attendance history of completed courses

FIRST = {
    "Male": ["Aziz", "Bekzod", "Daniel", "Jasur", "Minjun", "Otabek", "Sardor", "Timur",
             "Jiho", "Rustam", "Kamron", "Adam", "Seojun", "Doyun", "Javohir", "Sherzod",
             "Lucas", "Ethan", "Hyunwoo", "Ulugbek", "Ivan", "Minh", "Wei", "Arjun",
             "Farrukh", "Junho", "Islom", "Noah", "Dmitri", "Eunwoo"],
    "Female": ["Dilnoza", "Madina", "Seoyeon", "Nilufar", "Sevara", "Jiwoo", "Malika",
               "Sara", "Zarina", "Hana", "Kamola", "Emma", "Soyul", "Haeun", "Shahzoda",
               "Gulnora", "Sofia", "Olivia", "Yuna", "Anna", "Linh", "Mei", "Priya",
               "Aziza", "Chaewon", "Mia", "Feruza", "Elena", "Nigora", "Sumin"],
}
LAST = ["Karimov", "Yusupov", "Kim", "Lee", "Park", "Rahimov", "Tursunov", "Choi",
        "Smith", "Nazarov", "Ismoilov", "Jung", "Kang", "Cho", "Yoon", "Aliyev",
        "Saidov", "Ergashev", "Han", "Shin", "Brown", "Nguyen", "Wang", "Petrov",
        "Mirzaev", "Kholmatov", "Seo", "Lim", "Garcia", "Sharma"]
# how often students come from each city
CITIES = {"Incheon": 62, "Seoul": 16, "Bucheon": 10, "Siheung": 7, "Ansan": 5}
# age group -> (how common, first birth year, last birth year)
AGE_GROUPS = {"Middle school": (12, 2011, 2013), "High school": (26, 2008, 2010),
              "University": (38, 2001, 2007), "Working adult": (24, 1985, 2000)}

# full name, specialty
INSTRUCTORS = [
    ("Nodira Ashurova", "Programming"), ("Daniel Moon", "Programming"),
    ("Sanjar Qodirov", "Programming"), ("Yerin Baek", "Programming"),
    ("James Whitfield", "Languages"), ("Park Hyejin", "Languages"),
    ("Laura Bennett", "Languages"), ("Oh Seungmin", "Languages"),
    ("Dilshod Umarov", "Languages"), ("Grace Holloway", "Exam Prep"),
    ("Kwon Taeyang", "Exam Prep"), ("Michael Reyes", "Exam Prep"),
    ("Farrukh Salimov", "Data and AI"), ("Ryu Dahye", "Data and AI"),
    ("Anita Kovacs", "Data and AI"), ("Bobur Hamidov", "Business"),
    ("Nam Jiyoung", "Business"), ("Peter Lindqvist", "Business"),
    ("Moon Chaerin", "Design"), ("Kamila Yuldasheva", "Design"),
]

# department, course name, level, fee
CATALOGUE = [
    ("Programming", "Python Programming", "Beginner", 180),
    ("Programming", "Python Programming", "Intermediate", 210),
    ("Programming", "Python Programming", "Advanced", 260),
    ("Programming", "Web Development", "Beginner", 200),
    ("Programming", "Web Development", "Intermediate", 240),
    ("Programming", "Java Programming", "Beginner", 190),
    ("Programming", "Java Programming", "Intermediate", 230),
    ("Programming", "C Programming", "Beginner", 170),
    ("Programming", "Algorithms", "Intermediate", 220),
    ("Programming", "Mobile App Development", "Advanced", 290),
    ("Languages", "Korean Language", "Beginner", 130),
    ("Languages", "Korean Language", "Intermediate", 150),
    ("Languages", "Korean Language", "Advanced", 170),
    ("Languages", "General English", "Beginner", 130),
    ("Languages", "General English", "Intermediate", 145),
    ("Languages", "Business English", "Intermediate", 160),
    ("Languages", "Academic Writing", "Advanced", 165),
    ("Languages", "Chinese Language", "Beginner", 140),
    ("Languages", "Japanese Language", "Beginner", 140),
    ("Languages", "Speaking Club", "Intermediate", 90),
    ("Exam Prep", "IELTS Preparation", "Intermediate", 220),
    ("Exam Prep", "IELTS Preparation", "Advanced", 250),
    ("Exam Prep", "TOPIK Preparation", "Beginner", 160),
    ("Exam Prep", "TOPIK Preparation", "Intermediate", 180),
    ("Exam Prep", "TOPIK Preparation", "Advanced", 200),
    ("Exam Prep", "TOEIC Preparation", "Intermediate", 190),
    ("Exam Prep", "SAT Math", "Advanced", 240),
    ("Exam Prep", "University Entrance Math", "Intermediate", 210),
    ("Data and AI", "Data Analysis with pandas", "Intermediate", 230),
    ("Data and AI", "SQL and Databases", "Beginner", 180),
    ("Data and AI", "Statistics", "Beginner", 170),
    ("Data and AI", "Machine Learning", "Advanced", 320),
    ("Data and AI", "Data Visualization", "Intermediate", 200),
    ("Data and AI", "Excel for Analysts", "Beginner", 120),
    ("Business", "Digital Marketing", "Beginner", 170),
    ("Business", "Accounting Basics", "Beginner", 160),
    ("Business", "Project Management", "Intermediate", 210),
    ("Business", "Entrepreneurship", "Beginner", 150),
    ("Business", "Financial Literacy", "Beginner", 110),
    ("Business", "Office Productivity", "Beginner", 100),
    ("Design", "Graphic Design", "Beginner", 180),
    ("Design", "Graphic Design", "Intermediate", 220),
    ("Design", "UI and UX Design", "Intermediate", 240),
    ("Design", "Video Editing", "Beginner", 170),
    ("Design", "3D Modelling", "Intermediate", 250),
    ("Design", "Photography", "Beginner", 130),
    ("Programming", "Game Development", "Intermediate", 250),
    ("Languages", "Pronunciation Workshop", "Beginner", 85),
]
# how demanding each department is: (attendance shift, score shift)
DEPARTMENT_EFFECT = {"Programming": (-0.06, -4.5), "Languages": (0.01, 1.5),
                     "Exam Prep": (0.03, 0.5), "Data and AI": (-0.03, -2.5),
                     "Business": (-0.09, 0.0), "Design": (0.00, 4.0)}
PAIRS = [("Mon", "Wed"), ("Tue", "Thu"), ("Wed", "Fri"), ("Mon", "Fri"), ("Tue", "Sat"),
         ("Thu", "Sat")]
TIMES = ["09:00", "11:00", "14:00", "16:00", "18:00", "19:30"]
ROOMS = ["R101", "R102", "R103", "R201", "R202", "R203", "Lab A", "Lab B", "Studio"]
DAYS = {"Mon": 0, "Tue": 1, "Wed": 2, "Thu": 3, "Fri": 4, "Sat": 5, "Sun": 6}


def is_empty():
    return all(storage.load(name).empty for name in RECORD_TABLES)


def _frame(name, rows):
    return pd.DataFrame(rows, columns=TABLES[name]["columns"]).fillna("")


def _number(rows, key, prefix, width, order):
    """Sort rows and give them IDs in that order."""
    rows.sort(key=lambda row: row[order])
    for n, row in enumerate(rows, start=1):
        row[key] = prefix + str(n).zfill(width)


def _class_days(schedule, first, last):
    """Every date from first to last that matches a schedule like "Mon/Wed 18:00"."""
    wanted = {DAYS[part] for part in schedule.split()[0].split("/")}
    day, found = first, []
    while day <= last:
        if day.weekday() in wanted:
            found.append(day)
        day += timedelta(days=1)
    return found


def _courses(rng):
    rows, load = [], {name: 0 for name, _ in INSTRUCTORS}
    for n, (department, name, level, fee) in enumerate(CATALOGUE, start=1):
        # the least busy instructor of the department teaches the course
        options = [teacher for teacher, subject in INSTRUCTORS if subject == department]
        teacher = min(options, key=lambda t: load[t])
        load[teacher] += 1
        pair = rng.choice(PAIRS)
        rows.append({
            "course_id": "C%03d" % n, "course_name": name, "category": department,
            "level": level, "instructor": teacher,
            "schedule": "/".join(pair) + " " + rng.choice(TIMES),
            "room": rng.choice(ROOMS), "capacity": rng.choice([24, 28, 30, 32, 36]),
            "fee": "%.2f" % fee, "status": "Open"})
    return rows


def _students(rng, statuses):
    people = []
    for n, status in enumerate(statuses, start=1):
        gender = rng.choice(["Male", "Female"])
        group = rng.choices(list(AGE_GROUPS),
                            weights=[v[0] for v in AGE_GROUPS.values()])[0]
        _, first_year, last_year = AGE_GROUPS[group]
        people.append({
            "key": n, "full_name": rng.choice(FIRST[gender]) + " " + rng.choice(LAST),
            "gender": gender,
            "birth_date": date(rng.randint(first_year, last_year), rng.randint(1, 12),
                               rng.randint(1, 28)).isoformat(),
            "city": rng.choices(list(CITIES), weights=list(CITIES.values()))[0],
            "status": status,
            # hidden trait that links attendance, scores and payment habits
            "effort": rng.betavariate(2.5, 4) if rng.random() < 0.08
                      else rng.betavariate(8, 2.2)})
    return people


def _assign(rng, people, courses):
    """Decide who studies what. Returns (student, course, status) triples."""
    seats = {c["course_id"]: min(c["capacity"],
                                 round(c["capacity"] * rng.uniform(0.66, 1.12)))
             for c in courses}
    chosen = {p["key"]: set() for p in people}
    plan = []

    def add(person, course_id, status):
        chosen[person["key"]].add(course_id)
        plan.append((person, course_id, status))

    active = [p for p in people if p["status"] == "Active"]
    rng.shuffle(active)
    for person in active:                      # everyone Active gets one course
        open_ids = [c for c in seats if seats[c] > 0]
        if not open_ids:
            break
        course_id = rng.choices(open_ids, weights=[seats[c] for c in open_ids])[0]
        seats[course_id] -= 1
        add(person, course_id, "Active")
    for course_id in seats:                    # fill the remaining planned seats
        extra = [p for p in active if course_id not in chosen[p["key"]]
                 and len(chosen[p["key"]]) < 3]
        for person in rng.sample(extra, min(seats[course_id], len(extra))):
            if len(chosen[person["key"]]) < 3:
                add(person, course_id, "Active")

    taken = {c["course_id"]: 0 for c in courses}
    for _, course_id, _ in plan:
        taken[course_id] += 1
    for course in courses:                     # waitlists for full courses only
        course_id = course["course_id"]
        if taken[course_id] >= course["capacity"]:
            course["status"] = "Full"
            others = [p for p in active if course_id not in chosen[p["key"]]]
            for person in rng.sample(others, rng.randint(1, 6)):
                add(person, course_id, "Waitlist")

    ids = [c["course_id"] for c in courses]
    for person in people:                      # history
        status = person["status"]
        if status == "Graduated":
            done, dropped = rng.choice([2, 2, 3]), 0
        elif status == "Inactive":
            done, dropped = rng.choice([0, 1, 1, 2]), int(rng.random() < 0.55)
        else:
            done = rng.choices([0, 1, 2], weights=[45, 40, 15])[0]
            dropped = int(rng.random() < 0.07)
        if status == "Inactive" and not done and not dropped:
            dropped = 1
        free = [c for c in ids if c not in chosen[person["key"]]]
        for number, course_id in enumerate(rng.sample(free, done + dropped)):
            add(person, course_id, "Completed" if number < done else "Dropped")
    return plan


def generate(today=None, seed=9, student_count=STUDENTS):
    """Build every table. Returns {table name: DataFrame}."""
    today = today or date.today()
    rng = random.Random(seed)

    courses = _courses(rng)
    by_id = {c["course_id"]: c for c in courses}
    statuses = (["Active"] * round(student_count * 0.68)
                + ["Graduated"] * round(student_count * 0.21))
    statuses += ["Inactive"] * (student_count - len(statuses))
    rng.shuffle(statuses)
    people = _students(rng, statuses)

    # some classes are simply harder to keep up with than others
    course_effect = {c["course_id"]: rng.uniform(-0.11, 0.03) for c in courses}
    enrolls, sessions = [], []
    for person, course_id, status in _assign(rng, people, courses):
        course = by_id[course_id]
        end, score, attended_days = "", "", []
        attend_shift, score_shift = DEPARTMENT_EFFECT[course["category"]]
        attend_shift += course_effect[course_id]
        quality = score_shift + 40 * course_effect[course_id]
        if status == "Active":
            joined = today - timedelta(days=rng.randint(1, 240))
            first = max(joined, today - timedelta(weeks=ACTIVE_SESSIONS_WEEKS))
            attended_days = _class_days(course["schedule"], first,
                                        today - timedelta(days=1))
            if len(attended_days) >= 4:        # current progress score
                score = 38 + 58 * person["effort"] + quality + rng.gauss(0, 6)
        elif status == "Waitlist":
            joined = today - timedelta(days=rng.randint(1, 18))
        else:
            joined = today - timedelta(days=rng.randint(115, 640))
            if status == "Completed":
                finished = joined + timedelta(days=rng.randint(84, 112))
                score = 40 + 57 * person["effort"] + quality + rng.gauss(0, 6)
                attended_days = _class_days(course["schedule"], joined,
                                            finished)[-PAST_SESSIONS:]
            else:
                finished = joined + timedelta(days=rng.randint(10, 60))
            end = finished.isoformat()
        enrolls.append({
            "student_key": person["key"], "course_id": course_id, "status": status,
            "enroll_date": joined.isoformat(), "end_date": end,
            "score": "" if score == "" else "%.1f" % min(100, max(20, score))})
        effort = person["effort"]
        late = 0.04 + 0.08 * (1 - effort)
        present = min(0.97 - late, max(0.2, 0.15 + 0.97 * effort + attend_shift))
        for day in attended_days:
            mark = rng.choices(["Present", "Late", "Absent"],
                               weights=[present, late, 1 - present - late])[0]
            sessions.append({"student_key": person["key"], "course_id": course_id,
                             "date": day.isoformat(), "status": mark})

    # nobody enrolls before registering; IDs follow the registration order
    first_enrolled = {}
    for row in enrolls:
        key = row["student_key"]
        first_enrolled[key] = min(row["enroll_date"],
                                  first_enrolled.get(key, row["enroll_date"]))
    for person in people:
        earliest = date.fromisoformat(first_enrolled.get(
            person["key"], (today - timedelta(days=rng.randint(1, 40))).isoformat()))
        person["registered_on"] = (earliest - timedelta(days=rng.randint(0, 12))
                                   ).isoformat()
    _number(people, "student_id", "S", 4, "registered_on")
    student_ids = {p["key"]: p["student_id"] for p in people}
    for n, person in enumerate(people, start=1):
        person["email"] = "student%04d@example.com" % n
        person["phone"] = "010-0000-%04d" % n
    for row in enrolls + sessions:
        row["student_id"] = student_ids[row["student_key"]]

    effort_of = {p["student_id"]: p["effort"] for p in people}
    invoices = []
    for row in enrolls:
        if row["status"] not in ("Active", "Completed"):
            continue
        fee = float(by_id[row["course_id"]]["fee"])
        due = fee
        billed = date.fromisoformat(row["enroll_date"])
        deadline = billed + timedelta(days=30 if row["status"] == "Completed"
                                      else rng.choice([30, 45, 60, 90]))
        careful = effort_of[row["student_id"]]
        if row["status"] == "Completed":
            odds = [0.975, 0.015, 0.01]
        elif deadline < today:
            odds = [0.86 + 0.1 * careful, 0.04, max(0.01, 0.1 - 0.1 * careful)]
        else:
            odds = [0.52, 0.14, 0.34]
        kind = rng.choices(["Paid", "Partial", "Unpaid"], weights=odds)[0]
        paid = {"Paid": due, "Partial": round(due * rng.choice([0.3, 0.5, 0.7]), 2),
                "Unpaid": 0}[kind]
        last_day = min(billed + timedelta(days=40), today - timedelta(days=1))
        paid_on = billed + timedelta(days=rng.randint(0, max(0, (last_day - billed).days)))
        invoices.append({
            "student_id": row["student_id"], "course_id": row["course_id"],
            "invoice_date": billed.isoformat(),
            "amount_due": "%.2f" % due, "amount_paid": "%.2f" % paid,
            "due_date": deadline.isoformat(),
            "paid_date": paid_on.isoformat() if paid else "",
            "method": rng.choices(["Card", "Bank transfer", "Cash"],
                                  weights=[52, 33, 15])[0] if paid else "",
            "status": kind})

    _number(enrolls, "enrollment_id", "E", 5, "enroll_date")
    _number(sessions, "attendance_id", "A", 6, "date")
    _number(invoices, "payment_id", "P", 5, "invoice_date")

    rows = {"students": people, "courses": courses, "enrollments": enrolls,
            "attendance": sessions, "payments": invoices,
            "activity_log": _history(today, enrolls, invoices)}
    return {name: _frame(name, rows[name]).astype(str) for name in TABLES}


def _history(today, enrolls, invoices):
    """A short activity log: the latest enrollments and payments."""
    events = [(r["enroll_date"], "ENROLL", "enrollment", r["enrollment_id"],
               r["student_id"] + " in " + r["course_id"] + " (" + r["status"] + ")")
              for r in enrolls if r["status"] in ("Active", "Waitlist")]
    events += [(r["paid_date"], "PAYMENT", "payment", r["payment_id"],
                r["amount_paid"] + " " + r["method"])
               for r in invoices if r["paid_date"]]
    events = sorted(e for e in events if e[0] < today.isoformat())[-60:]
    log = [{"timestamp": "%s %02d:%02d:00" % (day, 9 + n % 9, n * 7 % 60),
            "action": action, "entity": entity, "entity_id": key, "details": details}
           for n, (day, action, entity, key, details) in enumerate(events)]
    log.append({"timestamp": datetime.combine(today, datetime.min.time()
                                              ).strftime("%Y-%m-%d %H:%M:%S"),
                "action": "SAMPLE", "entity": "center", "entity_id": "demo",
                "details": "Synthetic dataset loaded"})
    _number(log, "log_id", "G", 6, "timestamp")
    return log


def load(today=None, seed=9):
    """Fill an empty CRM with synthetic records. Returns how many of each."""
    if not is_empty():
        raise ValidationError("Sample data can only be loaded into an empty CRM, "
                              "so your records are never overwritten.")
    tables = generate(today, seed)
    keep_log = not storage.load("activity_log").empty
    for name, df in tables.items():
        if name == "activity_log" and keep_log:
            continue
        storage.save(df, name)
    return {name: len(tables[name]) for name in RECORD_TABLES}


def export(folder=None, today=None, seed=9):
    """Write the dataset as CSV files, including the wide analysis table."""
    today = today or date.today()
    folder = folder or config.SAMPLE_DIR
    folder.mkdir(parents=True, exist_ok=True)
    tables = generate(today, seed)
    files = {name: tables[name] for name in RECORD_TABLES}
    files["enrollment_records_flat"] = reports.flat_table(tables, today)
    for name, df in files.items():
        df.to_csv(folder / (name + ".csv"), index=False)
    (folder / "README.md").write_text(_describe(files, today), encoding="utf-8")
    return {name: df.shape for name, df in files.items()}


NOTES = {
    "students": "One row per student: profile, contact and status.",
    "courses": "Courses with department, instructor, schedule, room, seats and fee.",
    "enrollments": "Which student takes which course, with status and score.",
    "attendance": "One row per student per class session.",
    "payments": "One invoice per billed enrollment.",
    "enrollment_records_flat": "Everything joined: one row per enrollment, for analysis.",
}


def _describe(files, today):
    lines = ["# Synthetic dataset", "",
             "Generated by `python -m modules.sample_data` for " + today.isoformat()
             + ". Every person, contact and amount is made up.", "",
             "Attendance, scores and payment habits are linked on purpose by a hidden "
             "per-student trait, so do not read the patterns as real findings.", "",
             "| File | Rows | Variables | Contents |", "| --- | ---: | ---: | --- |"]
    for name, df in files.items():
        lines.append("| {}.csv | {:,} | {} | {} |".format(
            name, len(df), df.shape[1], NOTES[name]))
    lines += ["", "## Variables", ""]
    for name, df in files.items():
        lines.append("**{}**: {}".format(name, ", ".join("`%s`" % c for c in df.columns)))
        lines.append("")
    lines += ["`score` is 0 to 100: the final score of a completed course, or the progress "
              "score of a running one.",
              "`attendance_rate` = (present + late) / sessions * 100.", ""]
    return "\n".join(lines)


if __name__ == "__main__":
    for name, (rows, columns) in export().items():
        print(f"data/sample/{name}.csv: {rows:,} rows, {columns} columns")
    if "--load" in sys.argv:
        try:
            print("Loaded into data/crm:", load())
        except ValidationError as error:
            print(error)
