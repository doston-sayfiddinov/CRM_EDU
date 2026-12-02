# All business rules for students: add, edit, delete, search.
# Pages call these functions and never touch the CSV files directly.
from datetime import date

import pandas as pd

from modules import activity_log, storage
from modules.schema import CHOICES
from modules.validation import (ValidationError, check_choice, check_date,
                                check_email, check_phone, require_text)

TABLE = "students"
EDITABLE = ["full_name", "gender", "birth_date", "email", "phone", "city", "status"]


def _clean(fields, students, own_id=None):
    """Validate the given fields and return them cleaned."""
    clean = {}
    for key, value in fields.items():
        if key == "full_name":
            clean[key] = require_text(value, "Full name")
        elif key == "gender":
            clean[key] = check_choice(value, "Gender", CHOICES["gender"])
        elif key == "birth_date":
            text = str(value).strip()
            if text:
                text = check_date(text, "Birth date")
                if text > date.today().isoformat():
                    raise ValidationError("Birth date cannot be in the future.")
            clean[key] = text
        elif key == "email":
            email = check_email(value)
            if email:
                others = students[students["student_id"] != own_id]
                if email in others["email"].values:
                    raise ValidationError("This email is already used by another student.")
            clean[key] = email
        elif key == "phone":
            clean[key] = check_phone(value)
        elif key == "city":
            clean[key] = require_text(value, "City") if str(value).strip() else ""
        elif key == "status":
            clean[key] = check_choice(value, "Status", CHOICES["student_status"])
        else:
            raise ValidationError("Unknown field: " + str(key))
    return clean


def list_students():
    return storage.load(TABLE)


def get_student(student_id):
    """Return one student as a dict, or None if not found."""
    df = storage.load(TABLE)
    found = df[df["student_id"] == student_id]
    if found.empty:
        return None
    return found.iloc[0].to_dict()


def search_students(query="", status=None):
    """Case-insensitive search in id, name, email, phone and city."""
    df = storage.load(TABLE)
    if status:
        df = df[df["status"] == status]
    query = str(query).strip().lower()
    if query:
        text = (df["student_id"] + " " + df["full_name"] + " " + df["email"]
                + " " + df["phone"] + " " + df["city"]).str.lower()
        df = df[text.str.contains(query, regex=False)]
    return df


def add_student(full_name, gender, birth_date="", email="", phone="",
                city="", status="Active"):
    """Add a student and return the new ID."""
    df = storage.load(TABLE)
    clean = _clean({"full_name": full_name, "gender": gender, "birth_date": birth_date,
                    "email": email, "phone": phone, "city": city, "status": status}, df)

    student_id = storage.next_id(TABLE)
    row = {col: "" for col in df.columns}
    row.update(clean)
    row["student_id"] = student_id
    row["registered_on"] = date.today().isoformat()

    df = pd.concat([df, pd.DataFrame([row])], ignore_index=True)
    storage.save(df, TABLE)
    activity_log.log("ADD", "student", student_id, clean["full_name"])
    return student_id


def edit_student(student_id, **changes):
    """Change one or more fields, e.g. edit_student("S0001", city="Seoul")."""
    df = storage.load(TABLE)
    position = df.index[df["student_id"] == student_id]
    if len(position) == 0:
        raise ValidationError("Student " + str(student_id) + " was not found.")
    for key in changes:
        if key not in EDITABLE:
            raise ValidationError("Field cannot be edited: " + str(key))

    clean = _clean(changes, df, own_id=student_id)
    for key, value in clean.items():
        df.loc[position[0], key] = value
    storage.save(df, TABLE)
    activity_log.log("EDIT", "student", student_id, ", ".join(clean.keys()))


def delete_student(student_id):
    """Delete a student only if no other records depend on them."""
    df = storage.load(TABLE)
    position = df.index[df["student_id"] == student_id]
    if len(position) == 0:
        raise ValidationError("Student " + str(student_id) + " was not found.")

    for table in ["enrollments", "attendance", "payments"]:
        records = storage.load(table)
        if student_id in records["student_id"].values:
            raise ValidationError(
                "Cannot delete: this student has records in " + table + ". "
                "Set the status to Inactive instead.")

    df = df.drop(position[0])
    storage.save(df, TABLE)
    activity_log.log("DELETE", "student", student_id)