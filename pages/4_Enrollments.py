# Enrollments: who is in which course, the waitlist, drop, complete and delete.
import streamlit as st

from components import ui
from modules import courses, enrollments, students
from modules.schema import CHOICES
from modules.validation import ValidationError

ui.setup("Enrollments")
ui.header("Enrollments", "Place students in courses and manage waitlists.")

view = enrollments.enrollments_view()
counts = view["status"].value_counts()
ui.stat_cards([
    ("Active", "{:,}".format(counts.get("Active", 0)), "Studying now", ui.BLUE),
    ("Waitlist", "{:,}".format(counts.get("Waitlist", 0)), "Waiting for a seat",
     ui.AMBER),
    ("Completed", "{:,}".format(counts.get("Completed", 0)), "Finished courses",
     ui.GREEN),
    ("Dropped", "{:,}".format(counts.get("Dropped", 0)), "Left before the end", ui.GREY),
])

SEARCHED = ["enrollment_id", "student_id", "student", "course_id", "course_name"]
tab_all, tab_new, tab_manage, tab_delete = st.tabs(
    ["All enrollments", "Enroll a student", "Drop or complete", "Delete"])

with tab_all:
    c1, c2, c3 = st.columns([3, 1, 1])
    query = c1.text_input("Search", placeholder="Student, course or ID")
    departments = sorted(x for x in view["category"].unique() if x)
    department = c2.selectbox("Department", ["All"] + departments)
    status = c3.selectbox("Status", ["All"] + CHOICES["enrollment_status"])
    shown = view
    if department != "All":
        shown = shown[shown["category"] == department]
    if status != "All":
        shown = shown[shown["status"] == status]
    shown = ui.search(shown, query, SEARCHED).sort_values("enrollment_id",
                                                          ascending=False)
    st.caption("{:,} enrollments match, newest first.".format(len(shown)))
    ui.table(shown, ["enrollment_id", "student", "course_name", "level", "category",
                     "status", "enroll_date", "end_date", "score"],
             limit=500, height=460, empty="No enrollments match these filters.")
    if not shown.empty:
        ui.download("Download as CSV", shown, "enrollments.csv")

with tab_new:
    people = students.search_students(status="Active")
    stats = courses.courses_with_stats()
    stats = stats[stats["status"] != "Closed"].copy()
    if people.empty:
        st.info("There are no Active students. Add one on the Students page.")
    elif stats.empty:
        st.info("There are no courses open for enrollment. Add one on the Courses page.")
    else:
        stats["seats"] = stats["seats_left"].map(
            lambda n: f"{n} seats left" if n > 0 else "full, joins waitlist")
        with st.form("enroll_form"):
            student_id = ui.pick("Student", ui.student_names(people))
            course_id = ui.pick("Course", ui.labels(stats, "course_id", "course_name",
                                                    "level", "schedule", "seats"))
            submitted = st.form_submit_button("Enroll", type="primary")
        if submitted:
            try:
                new_id, new_status = enrollments.enroll(student_id, course_id)
            except ValidationError as error:
                st.error(str(error))
            else:
                ui.done(f"The course is full. Enrollment {new_id} joined the waitlist."
                        if new_status == "Waitlist"
                        else f"Enrollment {new_id} created (Active).")

with tab_manage:
    current = view[view["status"].isin(["Active", "Waitlist"])]
    query = st.text_input("Find the enrollment", placeholder="Student or course name",
                          key="manage_search")
    current = ui.search(current, query, SEARCHED)
    if current.empty:
        st.info("No Active or Waitlist enrollment matches.")
    else:
        chosen = ui.pick("Choose an enrollment", ui.labels(
            current, "enrollment_id", "student", "course_name", "level", "status"))
        is_active = enrollments.get_enrollment(chosen)["status"] == "Active"
        st.caption("A freed seat goes to the next student on the waitlist.")
        with st.form("finish_form_" + chosen):
            score = st.number_input("Final score (optional, 0 to 100)", min_value=0.0,
                                    max_value=100.0, value=None, step=1.0,
                                    disabled=not is_active)
            b1, b2 = st.columns(2)
            completed = b1.form_submit_button("Mark as completed", type="primary",
                                              disabled=not is_active, width="stretch")
            dropped = b2.form_submit_button("Drop enrollment", width="stretch")
        if completed or dropped:
            try:
                if completed:
                    enrollments.complete_enrollment(chosen, score)
                else:
                    enrollments.drop_enrollment(chosen)
            except ValidationError as error:
                st.error(str(error))
            else:
                ui.done("Enrollment " + chosen
                        + (" marked as completed." if completed else " was dropped."))

with tab_delete:
    st.caption("For entries made by mistake. An enrollment can be deleted only while it "
               "has no attendance and no invoice; otherwise drop it instead.")
    query = st.text_input("Find the enrollment", placeholder="Student, course or ID",
                          key="delete_search")
    matches = ui.search(view, query, SEARCHED).sort_values("enrollment_id",
                                                           ascending=False).head(200)
    if matches.empty:
        st.info("No enrollment matches.")
    else:
        target = ui.pick("Enrollment to delete (newest first)", ui.labels(
            matches, "enrollment_id", "student", "course_name", "status"),
            key="delete_pick")
        confirm = st.checkbox("Yes, I want to delete " + target, key="confirm_" + target)
        if st.button("Delete enrollment", disabled=not confirm):
            try:
                enrollments.delete_enrollment(target)
            except ValidationError as error:
                st.error(str(error))
            else:
                ui.done("Enrollment " + target + " was deleted.")
