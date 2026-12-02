# Attendance: take a class register, browse or delete records and see summaries.
from datetime import date

import streamlit as st

from components import ui
from modules import attendance, courses, dashboard
from modules.schema import CHOICES
from modules.validation import ValidationError

ui.setup("Attendance")
ui.header("Attendance", "Attendance rate = (Present + Late) / all recorded sessions.")

all_courses = courses.list_courses()
course_names = ui.labels(all_courses, "course_id", "course_name", "level")
everything = attendance.attendance_view()
low = attendance.low_attendance()

rate = (everything["status"].isin(attendance.ATTENDED).mean() * 100
        if len(everything) else None)
ui.stat_cards([
    ("Attendance", ui.percent(rate), "All recorded sessions", ui.GREEN),
    ("Records", "{:,}".format(len(everything)), "One per student per class", ui.BLUE),
    ("Absences", "{:,}".format(int((everything["status"] == "Absent").sum())),
     "Recorded as Absent", ui.AMBER),
    ("Low attendance", len(low), "Students below 70%", ui.RED),
])

tab_mark, tab_records, tab_rates = st.tabs(["Take attendance", "Records",
                                            "Attendance summary"])

with tab_mark:
    if all_courses.empty:
        st.info("There are no courses yet. Add one on the Courses page.")
    else:
        m1, m2 = st.columns([3, 1])
        session_day = m2.date_input("Class date", value=date.today(), max_value=date.today())
        session_date = session_day.isoformat()
        # classes scheduled on the chosen day come first in the list
        scheduled = list(dashboard.classes_on(session_date)["course_id"])
        ordered = {key: course_names[key] for key in scheduled}
        ordered.update(course_names)
        with m1:
            course_id = ui.pick("Course (classes on this day are listed first)", ordered)

        roster = attendance.session_roster(course_id, session_date)
        if roster.empty:
            st.info("No students are actively enrolled in this course.")
        else:
            options = CHOICES["attendance_status"]
            saved_before = roster["status"].ne("").any()
            st.caption("{} students{}".format(
                len(roster), ". Attendance is already saved for this date; saving "
                "again updates it." if saved_before else ""))
            keys = {sid: f"att_{course_id}_{session_date}_{sid}"
                    for sid in roster["student_id"]}
            for sid, status in zip(roster["student_id"], roster["status"]):
                if keys[sid] not in st.session_state:
                    st.session_state[keys[sid]] = (status if status in options
                                                   else options[0])
            a1, a2, _ = st.columns([1, 1, 2])
            for column, value in [(a1, "Present"), (a2, "Absent")]:
                if column.button("Mark all " + value.lower(), width="stretch"):
                    for key in keys.values():
                        st.session_state[key] = value

            with st.form("mark_form"):
                chosen = {}
                for sid, name in zip(roster["student_id"], roster["student"]):
                    label = sid + " · " + name
                    name_col, choice_col = st.columns([2, 3], vertical_alignment="center")
                    name_col.write(label)
                    chosen[sid] = choice_col.radio(
                        label, options, horizontal=True, key=keys[sid],
                        label_visibility="collapsed")
                saved = st.form_submit_button("Save attendance", type="primary")
            if saved:
                try:
                    result = attendance.mark(course_id, session_date, chosen)
                except ValidationError as error:
                    st.error(str(error))
                else:
                    ui.done("Attendance saved for {}: {} new, {} updated.".format(
                        session_date, result["added"], result["updated"]))

with tab_records:
    r1, r2, r3 = st.columns([2, 2, 1])
    with r1:
        picked = ui.pick("Course", {"All": "All courses", **course_names},
                         key="records_course")
    query = r2.text_input("Search student", placeholder="Name or ID")
    status = r3.selectbox("Status", ["All"] + CHOICES["attendance_status"])
    view = everything
    if picked != "All":
        view = view[view["course_id"] == picked]
    if status != "All":
        view = view[view["status"] == status]
    view = ui.search(view, query, ["student_id", "student"])
    st.caption("{:,} records match, newest first.".format(len(view)))
    ui.table(view, ["date", "course_name", "student_id", "student", "status"],
             limit=500, height=460, empty="No attendance records match.")
    if not view.empty:
        ui.download("Download as CSV", view, "attendance.csv")
        with st.expander("Delete a record entered by mistake"):
            st.caption("Search or filter above to find it. The newest 200 matches are "
                       "listed.")
            target = ui.pick("Record to delete", ui.labels(
                view.head(200), "attendance_id", "date", "course_name", "student",
                "status"), key="delete_record_pick")
            confirm = st.checkbox("Yes, I want to delete " + target,
                                  key="confirm_" + target)
            if st.button("Delete record", disabled=not confirm):
                try:
                    attendance.delete_record(target)
                except ValidationError as error:
                    st.error(str(error))
                else:
                    ui.done("Attendance record " + target + " was deleted.")

with tab_rates:
    by_course = attendance.rates_by_course()
    if by_course.empty:
        st.info("No attendance has been recorded yet.")
    else:
        ui.chart(by_course.head(10), "course", ["rate"], [ui.AMBER], "Rate (%)",
                 [0, 100], kind="barh", title="10 courses with the lowest attendance",
                 height=380)

        st.subheader("Students with low attendance")
        t1, t2 = st.columns(2)
        threshold = t1.slider("Show students below (%)", 10, 100, 70)
        sessions = t2.number_input("Minimum sessions recorded", min_value=1, value=3,
                                   step=1)
        ui.table(attendance.low_attendance(threshold, int(sessions)),
                 ["student_id", "student", "sessions", "attended", "rate"],
                 height=380, empty="No students match this rule.")

        with st.expander("Rates for one course"):
            one = ui.pick("Course", course_names, key="rates_course")
            ui.table(attendance.course_rates(one),
                     ["student_id", "student", "sessions", "attended", "rate"],
                     empty="No attendance recorded for this course.")
