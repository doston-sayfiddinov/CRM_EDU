# The design of every CRM table.
# If a column ever changes, change it here and nowhere else.

TABLES = {
    "students": {
        "file": "students.csv", "id_col": "student_id", "prefix": "S", "width": 4,
        "columns": ["student_id", "full_name", "gender", "birth_date", "email",
                    "phone", "city", "registered_on", "status"],
    },
    "courses": {
        "file": "courses.csv", "id_col": "course_id", "prefix": "C", "width": 3,
        "columns": ["course_id", "course_name", "category", "level", "instructor",
                    "schedule", "room", "capacity", "fee", "status"],
    },
    "enrollments": {
        "file": "enrollments.csv", "id_col": "enrollment_id", "prefix": "E", "width": 5,
        "columns": ["enrollment_id", "student_id", "course_id", "enroll_date", "status",
                    "end_date", "score"],
    },
    "attendance": {
        "file": "attendance.csv", "id_col": "attendance_id", "prefix": "A", "width": 6,
        "columns": ["attendance_id", "student_id", "course_id", "date", "status"],
    },
    "payments": {
        "file": "payments.csv", "id_col": "payment_id", "prefix": "P", "width": 5,
        "columns": ["payment_id", "student_id", "course_id", "invoice_date",
                    "amount_due", "amount_paid", "due_date", "paid_date", "method",
                    "status"],
    },
    "activity_log": {
        "file": "activity_log.csv", "id_col": "log_id", "prefix": "G", "width": 6,
        "columns": ["log_id", "timestamp", "action", "entity", "entity_id", "details"],
    },
}

# The tables that hold the center's records (the log is kept by the program).
RECORD_TABLES = ["students", "courses", "enrollments", "attendance", "payments"]

# Allowed values for dropdown-style fields.
CHOICES = {
    "student_status": ["Active", "Inactive", "Graduated"],
    "gender": ["Male", "Female"],
    "course_level": ["Beginner", "Intermediate", "Advanced"],
    "course_status": ["Open", "Full", "Closed"],
    "enrollment_status": ["Active", "Completed", "Dropped", "Waitlist"],
    "attendance_status": ["Present", "Absent", "Late"],
    "payment_status": ["Paid", "Partial", "Unpaid"],
    "payment_method": ["Cash", "Card", "Bank transfer"],
}
