# Dashboard (home page): students, courses, attendance and payments at a glance.
# This page only calls the modules; it never reads CSV files itself.
from datetime import date

import streamlit as st

from components import ui
from modules import dashboard, payments, profile, sample_data
from modules.validation import ValidationError

ui.setup("Dashboard")
today = date.today().isoformat()
ui.header("Dashboard", "Students, courses, attendance and payments at a glance.")

if sample_data.is_empty():
    with st.container(border=True):
        st.markdown("**The CRM is empty**")
        st.write("Load the synthetic dataset (1,500 students and 48 courses with their "
                 "enrollments, attendance and payments), or start by adding students and "
                 "courses.")
        b1, b2, _ = st.columns([1, 1, 2])
        if b1.button("Load sample data", type="primary", icon=":material/dataset:",
                     width="stretch"):
            try:
                with st.spinner("Creating records..."):
                    sample_data.load()
            except ValidationError as error:
                st.error(str(error))
            else:
                ui.done("Sample data loaded. All of it is synthetic.")
        if b2.button("Add my own", icon=":material/add:", width="stretch"):
            st.switch_page("pages/2_Students.py")
    st.stop()

# ---------- Headline numbers ----------
n = dashboard.kpis(today)
ui.stat_cards([
    ("Active students", "{:,}".format(n["students_active"]),
     "{} new in 30 days".format(dashboard.new_students(today)), ui.BLUE),
    ("Courses", "{:,}".format(n["courses_total"]),
     "{} not closed".format(n["courses_open"]), ui.BLUE),
    ("Active enrollments", "{:,}".format(n["enrollments_active"]),
     "{} on waitlists".format(n["waitlist"]), ui.TEAL),
    ("Attendance", ui.percent(n["attendance_rate"]),
     "{:,} class records".format(n["attendance_records"]), ui.GREEN),
    ("Fees collected", ui.money(n["collected"]),
     "{}% of {}".format(n["collection_rate"], ui.money(n["billed"])), ui.GREEN),
    ("Outstanding", ui.money(n["outstanding"]),
     "{} overdue".format(ui.money(n["overdue_amount"])), ui.RED),
])

# ---------- Trends ----------
st.subheader("Last 12 full months")
this_month = today[:7]


def full_months(data):
    return data[data["month"] < this_month].tail(12) if not data.empty else data


left, right = st.columns(2)
with left:
    ui.chart(full_months(dashboard.enrollments_per_month()), "month", ["enrollments"],
             [ui.BLUE], kind="line", title="New enrollments", height=280, half=True)
with right:
    ui.chart(full_months(dashboard.revenue_by_month()), "month", ["collected"],
             [ui.GREEN], kind="line", title="Money collected", height=280, half=True)

# ---------- Departments ----------
st.subheader("Departments")
ui.table(dashboard.department_summary(today),
         ["department", "students", "fill_rate", "attendance_rate", "collection_rate",
          "outstanding"])

# ---------- Needs attention ----------
st.subheader("Needs attention")
risky = profile.at_risk(today)
late = payments.overdue_view(today)
waiting = dashboard.waitlisted_courses()
tabs = st.tabs([f"Students at risk ({len(risky)})", f"Overdue invoices ({len(late)})",
                f"Waitlists ({len(waiting)})"])
with tabs[0]:
    ui.table(risky.sort_values(["flag_count", "attendance_rate"], ascending=[False, True]),
             ["student_id", "student", "attendance_rate", "overdue_amount", "flags"],
             limit=8, empty="No students are flagged.")
    st.page_link("pages/8_Reports.py", label="Open reports",
                 icon=":material/arrow_forward:")
with tabs[1]:
    ui.table(late, ["payment_id", "student", "course_name", "due_date", "balance"],
             limit=8, empty="No overdue invoices.")
    st.page_link("pages/6_Payments.py", label="Open payments",
                 icon=":material/arrow_forward:")
with tabs[2]:
    ui.table(waiting, ["course_id", "course_name", "level", "capacity", "waiting"],
             limit=8, empty="Nobody is waiting for a seat.")
    st.page_link("pages/4_Enrollments.py", label="Open enrollments",
                 icon=":material/arrow_forward:")
