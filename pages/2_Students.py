# Students: the directory, plus adding, editing and deleting students.
# This page only calls modules. It never reads CSV files itself.
from datetime import date

import streamlit as st

from components import ui
from modules import students
from modules.schema import CHOICES
from modules.validation import ValidationError

ui.setup("Students")
ui.header("Students", "Add, edit, delete, search and view students.")


def student_fields(current):
    """The inputs shared by the add and edit forms. Returns the entered values."""
    born = current.get("birth_date")
    status = current.get("status")
    c1, c2 = st.columns(2)
    values = {
        "full_name": c1.text_input("Full name *", current.get("full_name", "")),
        "gender": c2.selectbox("Gender *", CHOICES["gender"],
                               index=int(current.get("gender") == "Female")),
    }
    birth = c1.date_input("Birth date",
                          value=date.fromisoformat(born) if born else None,
                          min_value=date(1900, 1, 1), max_value=date.today())
    values["birth_date"] = birth.isoformat() if birth else ""
    values["email"] = c2.text_input("Email", current.get("email", ""))
    values["phone"] = c1.text_input("Phone", current.get("phone", ""))
    values["city"] = c2.text_input("City", current.get("city", ""))
    values["status"] = c1.selectbox(
        "Status", CHOICES["student_status"],
        index=CHOICES["student_status"].index(status)
        if status in CHOICES["student_status"] else 0)
    return values


@st.dialog("Add a new student", width="large")
def add_dialog():
    with st.form("add_student_form"):
        values = student_fields({})
        submitted = st.form_submit_button("Add student", type="primary")
    if submitted:
        try:
            new_id = students.add_student(**values)
        except ValidationError as error:
            st.error(str(error))
        else:
            ui.done("Student added with ID " + new_id + ".")


everyone = students.list_students()
by_status = everyone["status"].value_counts()
ui.stat_cards([
    ("Registered", "{:,}".format(len(everyone)), "All time", ui.BLUE),
    ("Active", "{:,}".format(by_status.get("Active", 0)), "Can be enrolled", ui.GREEN),
    ("Inactive", "{:,}".format(by_status.get("Inactive", 0)), "Not studying", ui.AMBER),
    ("Graduated", "{:,}".format(by_status.get("Graduated", 0)), "Finished", ui.GREY),
])

if st.button("Add student", type="primary", icon=":material/person_add:"):
    add_dialog()

tab_list, tab_edit = st.tabs(["Directory", "Edit or delete"])

with tab_list:
    c1, c2, c3 = st.columns([3, 1, 1])
    query = c1.text_input("Search", placeholder="Name, ID, email, phone or city")
    status = c2.selectbox("Status", ["All"] + CHOICES["student_status"])
    city = c3.selectbox("City", ["All"] + sorted(x for x in everyone["city"].unique() if x))
    result = everyone
    if status != "All":
        result = result[result["status"] == status]
    if city != "All":
        result = result[result["city"] == city]
    result = ui.search(result, query, ["student_id", "full_name", "email", "phone",
                                       "city"])
    st.caption("{:,} students match.".format(len(result)))
    ui.table(result, ["student_id", "full_name", "status", "gender", "birth_date",
                      "city", "phone", "email", "registered_on"],
             limit=1000, height=460, empty="No students match these filters.")
    if not result.empty:
        ui.download("Download these students (CSV, all columns)", result, "students.csv")

with tab_edit:
    if everyone.empty:
        st.info("There are no students to edit yet.")
    else:
        chosen = ui.pick("Choose a student", ui.student_names(everyone))
        current = students.get_student(chosen)
        # The key contains the ID, so the form refreshes when another student is chosen.
        with st.form("edit_form_" + chosen):
            values = student_fields(current)
            saved = st.form_submit_button("Save changes", type="primary")
        if saved:
            try:
                students.edit_student(chosen, **values)
            except ValidationError as error:
                st.error(str(error))
            else:
                ui.done("Changes saved for " + chosen + ".")

        with st.expander("Delete this student"):
            st.caption("Students who already have enrollments, attendance or payments "
                       "cannot be deleted. Set their status to Inactive instead.")
            confirm = st.checkbox("Yes, I want to delete " + chosen,
                                  key="confirm_" + chosen)
            if st.button("Delete student", disabled=not confirm):
                try:
                    students.delete_student(chosen)
                except ValidationError as error:
                    st.error(str(error))
                else:
                    ui.done("Student " + chosen + " was deleted.")
