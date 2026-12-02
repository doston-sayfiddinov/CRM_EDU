# Reports and export: filtered reports about the center's (synthetic) records.
import streamlit as st

from components import ui
from modules import attendance, courses, profile, reports, storage
from modules.schema import RECORD_TABLES

ui.setup("Reports and export")
ui.header("Reports and export", "Filter the records, review them and export CSV files.")

if storage.load("students").empty:
    st.info("Reports appear after students are added.")
    st.stop()

# ---------- Filters (used by every tab) ----------
all_courses = courses.list_courses()
f1, f2, f3, f4 = st.columns([2, 3, 1.3, 1.3])
departments = sorted(x for x in all_courses["category"].unique() if x)
department = f1.selectbox("Department", ["All"] + departments)
pool = all_courses if department == "All" else all_courses[
    all_courses["category"] == department]
with f2:
    course = ui.pick("Course", {"All": "All courses",
                                **ui.labels(pool, "course_id", "course_name", "level")})
start = f3.date_input("From", value=None)
end = f4.date_input("To", value=None)
if start and end and end < start:
    st.error("The 'To' date is before the 'From' date.")
    st.stop()
data = reports.filtered(department, course, start.isoformat() if start else "",
                        end.isoformat() if end else "")
st.caption("Dates apply to the enrollment date, the class date and the invoice date.")

enrolls, classes, invoices = data["enrollments"], data["attendance"], data["payments"]
rate = (classes["status"].isin(attendance.ATTENDED).mean() * 100
        if len(classes) else None)
ui.stat_cards([
    ("Enrollments", "{:,}".format(len(enrolls)),
     "{:,} students".format(enrolls["student_id"].nunique()), ui.BLUE),
    ("Attendance", ui.percent(rate), "{:,} class records".format(len(classes)), ui.GREEN),
    ("Billed", ui.money(invoices["amount_due"].sum()),
     "{:,} invoices".format(len(invoices)), ui.TEAL),
    ("Outstanding", ui.money(invoices["balance"].sum()),
     "{} overdue".format(ui.money(invoices.loc[invoices["overdue"], "balance"].sum())),
     ui.AMBER),
])


def export(summary, records, name):
    """Two downloads: the summary per course and the rows behind it."""
    if records.empty:
        return
    c1, c2, _ = st.columns([1.2, 1.2, 2])
    with c1:
        ui.download("Download this summary (CSV)", summary, name + "_summary.csv")
    with c2:
        ui.download("Download the records (CSV)", records, name + "_records.csv")


tab_enroll, tab_attend, tab_money, tab_risk, tab_data = st.tabs(
    ["Enrollments", "Attendance", "Payments", "Students at risk", "Full dataset"])

with tab_enroll:
    summary = reports.enrollment_summary(enrolls)
    ui.table(summary, height=420, empty="No enrollments match these filters.")
    export(summary, enrolls, "enrollments")

with tab_attend:
    summary = reports.attendance_summary(classes)
    if not summary.empty:
        ui.chart(reports.department_attendance(summary), "department", ["rate"],
                 [ui.GREEN], "Rate (%)", [0, 100], title="Attendance by department")
    ui.table(summary.sort_values("rate"), height=420,
             empty="No attendance records match these filters.")
    export(summary, classes, "attendance")

with tab_money:
    summary = reports.payment_summary(invoices)
    if not summary.empty:
        ui.chart(reports.by_department(summary, ["billed", "collected"]), "department",
                 ["billed", "collected"], [ui.BLUE, ui.GREEN], "Amount",
                 title="Billed and collected by department")
    ui.table(summary.sort_values("outstanding", ascending=False), height=420,
             empty="No invoices match these filters.")
    export(summary, invoices, "payments")

with tab_risk:
    st.caption("Simple rules, not predictions. An Active student is listed when "
               "attendance is below the chosen rate after enough sessions, or when an "
               "invoice is overdue. The whole record is used, so dates do not apply.")
    r1, r2 = st.columns(2)
    low_rate = r1.slider("Attendance below (%)", 10, 100, int(profile.LOW_RATE))
    sessions = r2.number_input("Minimum sessions recorded", min_value=1,
                               value=profile.MIN_SESSIONS, step=1)
    risky = reports.at_risk(department, course, float(low_rate), int(sessions))
    st.caption("{:,} students flagged.".format(len(risky)))
    ui.table(risky, ["student_id", "student", "sessions", "attendance_rate", "balance",
                     "overdue_amount", "flags"], height=420,
             empty="No students match these rules.")
    if not risky.empty:
        ui.download("Download this list (CSV)", risky, "at_risk_students.csv")

with tab_data:
    flat = reports.flat_table({name: storage.load(name) for name in RECORD_TABLES})
    flat = flat[flat["enrollment_id"].isin(enrolls["enrollment_id"])]
    st.caption("One row per enrollment with student, course, attendance and payment "
               "details: {:,} rows and {} variables.".format(*flat.shape))
    ui.table(flat, limit=200, height=420, empty="No enrollments match these filters.")
    if not flat.empty:
        ui.download("Download this dataset (CSV)", flat, "enrollment_records_flat.csv")
