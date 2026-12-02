# Courses: the course list with seats, plus adding, editing and deleting.
import streamlit as st

from components import ui
from modules import courses, dashboard
from modules.schema import CHOICES
from modules.validation import ValidationError

ui.setup("Courses")
ui.header("Courses", "Add, edit, delete, search and view courses.")

stats = courses.courses_with_stats()
stats["fill_rate"] = (stats["enrolled"] / (stats["enrolled"] + stats["seats_left"])
                      .where(lambda seats: seats > 0) * 100).round(1)

ui.stat_cards([
    ("Courses", len(stats), "{} open, {} full".format(
        int((stats["status"] == "Open").sum()),
        int((stats["status"] == "Full").sum())), ui.BLUE),
    ("Students in class", "{:,}".format(int(stats["enrolled"].sum())),
     "Active enrollments", ui.TEAL),
    ("Free seats", int(stats.loc[stats["status"] != "Closed", "seats_left"].sum()),
     "In courses not Closed", ui.GREEN),
    ("Waitlisted", int(dashboard.waitlisted_courses()["waiting"].sum()),
     "Waiting for a seat", ui.AMBER),
])


def course_fields(current):
    """The inputs shared by the add and edit forms."""
    def number(key, default):
        try:
            return float(current.get(key) or default)
        except ValueError:
            return default

    def choice(column, label, options, key):
        value = current.get(key)
        return column.selectbox(label, options,
                                index=options.index(value) if value in options else 0)

    c1, c2 = st.columns(2)
    return {
        "course_name": c1.text_input("Course name *", current.get("course_name", "")),
        "category": c2.text_input("Department *", current.get("category", ""),
                                  placeholder="Programming, Languages..."),
        "level": choice(c1, "Level *", CHOICES["course_level"], "level"),
        "instructor": c2.text_input("Instructor", current.get("instructor", "")),
        "capacity": int(c1.number_input("Seats *", min_value=1, max_value=500,
                                        value=int(number("capacity", 20)), step=1)),
        "fee": c2.number_input("Fee *", min_value=0.0, value=number("fee", 100.0),
                               step=10.0),
        "schedule": c1.text_input("Schedule", current.get("schedule", ""),
                                  placeholder="Mon/Wed 18:00"),
        "room": c2.text_input("Room", current.get("room", "")),
        "status": choice(c1, "Status", CHOICES["course_status"], "status"),
    }


tab_list, tab_add, tab_edit = st.tabs(["Course list", "Add course", "Edit or delete"])

with tab_list:
    c1, c2, c3 = st.columns([3, 1, 1])
    query = c1.text_input("Search", placeholder="Course, ID, instructor, room or schedule")
    departments = sorted(x for x in stats["category"].unique() if x)
    department = c2.selectbox("Department", ["All"] + departments)
    status = c3.selectbox("Status", ["All"] + CHOICES["course_status"])
    shown = stats
    if department != "All":
        shown = shown[shown["category"] == department]
    if status != "All":
        shown = shown[shown["status"] == status]
    shown = ui.search(shown, query, ["course_id", "course_name", "instructor", "room",
                                     "schedule"])
    ui.table(shown, ["course_id", "course_name", "level", "category", "instructor",
                     "schedule", "room", "enrolled", "capacity", "fill_rate", "fee",
                     "status"], height=480, empty="No courses match these filters.")
    if not shown.empty:
        ui.download("Download as CSV", shown, "courses.csv")

with tab_add:
    with st.form("add_course_form"):
        values = course_fields({})
        submitted = st.form_submit_button("Add course", type="primary")
    if submitted:
        try:
            new_id = courses.add_course(**values)
        except ValidationError as error:
            st.error(str(error))
        else:
            ui.done("Course added with ID " + new_id + ".")

with tab_edit:
    if stats.empty:
        st.info("There are no courses to edit yet.")
    else:
        chosen = ui.pick("Choose a course",
                         ui.labels(stats, "course_id", "course_name", "level"))
        st.caption("Students currently enrolled: " + str(courses.enrolled_count(chosen)))
        with st.form("edit_course_form_" + chosen):
            values = course_fields(courses.get_course(chosen))
            saved = st.form_submit_button("Save changes", type="primary")
        if saved:
            try:
                courses.edit_course(chosen, **values)
            except ValidationError as error:
                st.error(str(error))
            else:
                ui.done("Changes saved for " + chosen + ".")
        with st.expander("Delete this course"):
            st.caption("Courses that already have enrollments, attendance or payments "
                       "cannot be deleted. Set their status to Closed instead.")
            confirm = st.checkbox("Yes, I want to delete " + chosen,
                                  key="confirm_" + chosen)
            if st.button("Delete course", disabled=not confirm):
                try:
                    courses.delete_course(chosen)
                except ValidationError as error:
                    st.error(str(error))
                else:
                    ui.done("Course " + chosen + " was deleted.")
