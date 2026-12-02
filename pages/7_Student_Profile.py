# Student records: view one student's courses, attendance and payments.
# This page only calls modules. It never reads CSV files itself.
import streamlit as st

from components import ui
from modules import attendance, profile
from modules.validation import ValidationError

ui.setup("Student records")
ui.header("Student records", "View one student's courses, attendance and payments.")

names = ui.student_names()
if not names:
    st.info("There are no students yet. Add one on the Students page.")
else:
    wanted = st.session_state.pop("profile_student", None)
    if wanted in names:
        st.session_state["profile_pick"] = wanted
    elif st.session_state.get("profile_pick") not in names:
        st.session_state.pop("profile_pick", None)
    chosen = ui.pick("Choose a student", names, key="profile_pick")
    try:
        data = profile.get_profile(chosen)
    except ValidationError as error:
        st.error(str(error))
    else:
        person = data["student"]
        ui.fact_card(person["full_name"] + " (" + chosen + ")", [
            ("Status", person["status"]),
            ("Gender", person["gender"]),
            ("Birth date", person["birth_date"]),
            ("Email", person["email"]),
            ("Phone", person["phone"]),
            ("City", person["city"]),
            ("Registered", person["registered_on"]),
        ])
        for flag in data["flags"]:
            st.warning("Needs attention: " + flag)

        enrolls = data["enrollments"]
        rate = data["attendance_rate"]
        balance = data["balance"]
        ui.stat_cards([
            ("Active courses", int((enrolls["status"] == "Active").sum()),
             "{} in total".format(len(enrolls)), ui.BLUE),
            ("Attendance", ui.percent(rate),
             "{} sessions".format(data["attendance_sessions"]), ui.GREEN),
            ("Balance owed", ui.money(balance["balance"]),
             "{} paid".format(ui.money(balance["total_paid"])), ui.AMBER),
            ("Overdue", ui.money(balance["overdue_amount"]),
             "Past the due date", ui.RED),
        ])

        tabs = st.tabs(["Enrollments", "Attendance", "Payments"])
        with tabs[0]:
            ui.table(enrolls, ["course_name", "category", "level", "status",
                               "enroll_date", "end_date", "score"],
                     empty="This student is not enrolled in any course.")
        with tabs[1]:
            if data["attendance_by_course"].empty:
                st.info("No attendance has been recorded for this student.")
            else:
                records = attendance.attendance_view()
                records = records[records["student_id"] == chosen]
                records = records.sort_values(["date", "attendance_id"])
                for (_, name), group in records.groupby(["course_id", "course_name"]):
                    ui.attendance_progress(
                        name, list(zip(group["date"], group["status"])))
                ui.table(data["attendance_by_course"],
                         ["course_name", "sessions", "attended", "rate"])
                st.caption("Rate = (Present + Late) / recorded sessions.")
        with tabs[2]:
            ui.table(data["payments"],
                     ["payment_id", "course_name", "invoice_date", "due_date",
                      "amount_due", "amount_paid", "balance", "status", "method"],
                     empty="No invoices for this student.")
