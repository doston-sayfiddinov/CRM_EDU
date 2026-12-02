# Payments: invoices, recording money received and managing invoices.
# Each invoice's status comes from its amounts; "overdue" from its due date.
from datetime import date, timedelta

import streamlit as st

from components import ui
from modules import courses, enrollments, payments
from modules.schema import CHOICES
from modules.validation import ValidationError

ui.setup("Payments")
ui.header("Payments", "Record payments and follow outstanding balances. No currency symbol is used.")

today = date.today().isoformat()
totals = payments.summary(today)
ui.stat_cards([
    ("Billed", ui.money(totals["billed"]), "{:,} invoices".format(totals["invoices"]),
     ui.BLUE),
    ("Collected", ui.money(totals["collected"]),
     "{}% of billed".format(totals["collection_rate"]), ui.GREEN),
    ("Outstanding", ui.money(totals["outstanding"]), "Not yet paid", ui.AMBER),
    ("Overdue", ui.money(totals["overdue_amount"]),
     "{} invoices".format(totals["overdue_count"]), ui.RED),
])

view = payments.payments_view(today)
SEARCHED = ["payment_id", "student_id", "student", "course_id", "course_name"]
NAMES = ["payment_id", "student", "course_name"]


def amount_labels(frame):
    frame = frame.assign(owes=frame["balance"].map(lambda v: f"owes {v:,.2f}"))
    return ui.labels(frame, *NAMES, "owes")


tab_all, tab_pay, tab_invoice, tab_edit = st.tabs(
    ["Invoices", "Record payment", "Create invoice", "Edit or delete"])

with tab_all:
    f1, f2 = st.columns([3, 1])
    query = f1.text_input("Search", placeholder="Student, course or ID")
    status = f2.selectbox("Show", ["All", "Overdue"] + CHOICES["payment_status"])
    if status == "Overdue":
        shown = view[view["overdue"]].sort_values("due_date")
    else:
        shown = view if status == "All" else view[view["status"] == status]
        shown = shown.sort_values("payment_id", ascending=False)
    shown = ui.search(shown, query, SEARCHED)
    st.caption("{:,} invoices, balance {:,.2f}.".format(len(shown),
                                                        shown["balance"].sum()))
    ui.table(shown, ["payment_id", "student", "course_name", "invoice_date", "due_date",
                     "amount_due", "amount_paid", "balance", "status", "method"],
             limit=500, height=460, empty="No invoices match these filters.")
    if not shown.empty:
        ui.download("Download as CSV", shown, "invoices.csv")

with tab_pay:
    unpaid = view[view["status"] != "Paid"]
    query = st.text_input("Find the invoice", placeholder="Student name, course or ID",
                          key="pay_search")
    unpaid = ui.search(unpaid, query, SEARCHED)
    if unpaid.empty:
        st.info("No unpaid invoice matches.")
    else:
        chosen = ui.pick("Choose an invoice", amount_labels(unpaid))
        balance = float(unpaid.loc[unpaid["payment_id"] == chosen, "balance"].iloc[0])
        with st.form("pay_form_" + chosen):
            amount = st.number_input("Amount received *", min_value=0.01,
                                     max_value=balance, value=balance, step=10.0)
            method = st.selectbox("Payment method", CHOICES["payment_method"])
            paid_day = st.date_input("Payment date", value=date.today(),
                                     max_value=date.today())
            submitted = st.form_submit_button("Record payment", type="primary")
        if submitted:
            try:
                result = payments.record_payment(chosen, amount, method,
                                                 paid_day.isoformat())
            except ValidationError as error:
                st.error(str(error))
            else:
                ui.done("Payment recorded. Invoice {} is now {} (balance {:,.2f}).".format(
                    chosen, result["status"], result["balance"]))

with tab_invoice:
    billable = enrollments.enrollments_view()
    billable = billable[billable["status"].isin(payments.BILLABLE)]
    query = st.text_input("Find the enrollment", placeholder="Student or course name",
                          key="bill_search")
    billable = ui.search(billable, query, ["student_id", "student", "course_name"])
    if billable.empty:
        st.info("No Active or Completed enrollment matches.")
    else:
        chosen = ui.pick("Enrollment to bill", ui.labels(
            billable, "enrollment_id", "student", "course_name", "status"))
        row = billable[billable["enrollment_id"] == chosen].iloc[0]
        fee = float(courses.get_course(row["course_id"])["fee"] or 0)
        st.caption("Course fee {:,.2f}. You can change the amount.".format(fee))
        with st.form("invoice_form_" + chosen):
            amount = st.number_input("Amount due *", min_value=0.01,
                                     value=max(fee, 0.01), step=10.0)
            due_day = st.date_input("Due date", value=date.today() + timedelta(days=30))
            submitted = st.form_submit_button("Create invoice", type="primary")
        if submitted:
            try:
                new_id = payments.create_invoice(row["student_id"], row["course_id"],
                                                 amount, due_day.isoformat())
            except ValidationError as error:
                st.error(str(error))
            else:
                ui.done("Invoice " + new_id + " created.")

with tab_edit:
    query = st.text_input("Find the invoice", placeholder="Student name, course or ID",
                          key="edit_search")
    found = ui.search(view, query, SEARCHED)
    if found.empty:
        st.info("No invoice matches.")
    else:
        chosen = ui.pick("Choose an invoice", ui.labels(found, *NAMES, "status"),
                         key="edit_pick")
        current = payments.get_invoice(chosen)
        st.caption("Already paid on this invoice: {:,.2f}".format(
            float(current["amount_paid"] or 0)))
        with st.form("edit_invoice_form_" + chosen):
            e_amount = st.number_input(
                "Amount due", min_value=0.01,
                value=max(float(current["amount_due"] or 0), 0.01), step=10.0)
            e_due = st.date_input("Due date", value=date.fromisoformat(current["due_date"]))
            saved = st.form_submit_button("Save changes", type="primary")
        if saved:
            try:
                payments.edit_invoice(chosen, amount_due=e_amount,
                                      due_date=e_due.isoformat())
            except ValidationError as error:
                st.error(str(error))
            else:
                ui.done("Invoice " + chosen + " updated.")
        with st.expander("Delete this invoice"):
            st.caption("Only invoices with no payments recorded can be deleted.")
            confirm = st.checkbox("Yes, I want to delete " + chosen,
                                  key="confirm_" + chosen)
            if st.button("Delete invoice", disabled=not confirm):
                try:
                    payments.delete_invoice(chosen)
                except ValidationError as error:
                    st.error(str(error))
                else:
                    ui.done("Invoice " + chosen + " was deleted.")
