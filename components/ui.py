"""Shared presentation helpers; never modify CRM data."""
from base64 import b64encode
from datetime import date
from html import escape
from io import BytesIO

import matplotlib
import pandas as pd
import streamlit as st
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter

from modules import config, students

BLUE = "#245796"
TEAL = "#3E9AA3"
GREEN = "#2E9E6A"
AMBER = "#E09B2D"
RED = "#D9534F"
GREY = "#C9D1DB"
matplotlib.use("Agg")                    # draw charts without opening windows

PROFILE_PAGE = "pages/7_Student_Profile.py"

# Sidebar menu: the modules of the project proposal.
NAV = [
    ("", [("app.py", "Dashboard", "dashboard")]),
    ("STUDENTS AND COURSES", [("pages/2_Students.py", "Students", "group"),
                              (PROFILE_PAGE, "Student records", "person"),
                              ("pages/3_Courses.py", "Courses", "school")]),
    ("ENROLLMENT AND ATTENDANCE", [
        ("pages/4_Enrollments.py", "Enrollments", "assignment"),
        ("pages/5_Attendance.py", "Attendance", "event_available")]),
    ("PAYMENTS", [("pages/6_Payments.py", "Payments", "payments")]),
    ("ANALYTICS AND REPORTS", [
        ("pages/1_Analytics.py", "Data analytics", "analytics"),
        ("pages/9_Weekly_Analysis.py", "Weekly analysis", "menu_book"),
        ("pages/8_Reports.py", "Reports and export", "summarize")]),
]

CSS = """
<style>
.block-container {max-width: 1320px; padding: 3rem 2rem 3rem;}
[data-testid="stHeader"] {background: transparent;}
[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {gap: .35rem;}
[data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"] {padding: .35rem .7rem; border-radius: 8px;}
[data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"]:hover {background: #3A3F48;}
[data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"][aria-current="page"] {background: #245796;}
h1,h2,h3 {letter-spacing: -0.02em;}
.stButton button, .stDownloadButton button {border-radius: 8px;}
[data-testid="stDataFrame"] {border-radius: 10px; overflow: hidden;}
.et-nav {color: #8F98A6; font-size: .68rem; font-weight: 700; letter-spacing: .09em; padding: .55rem .7rem 0;}
.et-header {display: flex; justify-content: space-between; align-items: flex-end; gap: 12px; flex-wrap: wrap;
  border-bottom: 3px solid #245796; padding-bottom: 12px;}
.et-header h1 {font-size: 1.7rem; margin: 0; padding: 0; color: #17375F;}
.et-header p {margin: 2px 0 0; color: #66758A; font-size: .9rem;}
.et-date {background: #E3EDF9; color: #245796; border-radius: 8px; padding: 6px 12px; font-size: .82rem; white-space: nowrap;}
.et-stats-box {container-type: inline-size;}
.et-stats {display: grid; grid-template-columns: repeat(var(--cols), minmax(0, 1fr)); gap: 12px;}
.et-stat {background: #fff; border: 1px solid #DDE3EA; border-left: 4px solid var(--accent); border-radius: 10px; padding: 12px 14px;}
.et-stat .l {color: #66758A; font-size: .8rem;}
.et-stat .v {font-size: 1.55rem; font-weight: 700; line-height: 1.4; white-space: nowrap;}
.et-stat .n {color: #66758A; font-size: .75rem;}
.et-card {background: #fff; border: 1px solid #DDE3EA; border-radius: 10px; padding: 16px 20px;}
.et-chart {background: #fff; border: 1px solid #DDE3EA; border-radius: 10px; padding: 10px 12px;}
.et-chart img {display: block; width: 100%; height: auto;}
.et-figure img {width: auto; max-width: 100%; margin: 0 auto;}
.et-table {overflow-x: auto; background: #fff; border: 1px solid #DDE3EA; border-radius: 10px; padding: 8px 10px;}
.et-table table {border-collapse: collapse; font-size: .8rem; white-space: nowrap;}
.et-table th, .et-table td {border: 0; border-bottom: 1px solid #E8EDF3; padding: 4px 10px; text-align: right;}
.et-table p {margin: 4px 0 0; color: #66758A; font-size: .75rem;}
.et-card h3 {margin: 0 0 10px; padding: 0; font-size: 1.2rem;}
.et-facts {display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 10px 18px;}
.et-facts span {display: block; color: #7A8799; font-size: .74rem;}
.et-facts div {font-size: .9rem; overflow-wrap: anywhere;}
.et-progress {background: #fff; border: 1px solid #DDE3EA; border-radius: 10px; padding: 14px 18px; margin-bottom: 10px;}
.et-progress b {font-size: .98rem;}
.et-circles {display: flex; flex-wrap: wrap; gap: 6px; margin-top: 10px;}
.et-circle {width: 32px; height: 32px; border-radius: 50%; display: flex; align-items: center; justify-content: center;
  color: #fff; font-size: .74rem; font-weight: 700;}
.et-legend {color: #66758A; font-size: .78rem; margin-top: 10px;}
@media(max-width: 640px) {.block-container {padding: 3rem 1rem 2rem;}}
/* five or six cards go to three per row, then every set goes to two, so no card is left alone */
@container (max-width: 899px) {.et-stats.many {grid-template-columns: repeat(3, minmax(0, 1fr));}}
@container (max-width: 559px) {.et-stats, .et-stats.many {grid-template-columns: repeat(2, minmax(0, 1fr));}}
</style>
"""

# Column titles and number formats used by every table.
TITLES = {
    "student_id": "Student ID", "course_id": "Course ID", "enrollment_id": "Enrollment",
    "payment_id": "Invoice", "attendance_id": "Record", "full_name": "Name",
    "course_name": "Course", "category": "Department", "student": "Student",
    "enroll_date": "Enrolled on", "end_date": "Ended on", "registered_on": "Registered",
    "birth_date": "Birth date", "capacity": "Seats", "enrolled": "Enrolled",
    "seats_left": "Seats left", "fill_rate": "Seats filled",
    "attendance_rate": "Attendance", "rate": "Attendance",
    "collection_rate": "Collected %", "avg_score": "Avg score",
    "amount_due": "Amount due", "amount_paid": "Paid", "balance": "Balance",
    "overdue_amount": "Overdue amount", "due_date": "Due", "paid_date": "Last paid",
    "invoice_date": "Invoiced", "flag_count": "Flags", "flags": "Why",
}
MONEY = {"fee", "amount_due", "amount_paid", "balance", "overdue_amount", "billed",
         "collected", "outstanding"}
PERCENT = {"fill_rate", "attendance_rate", "rate", "collection_rate"}


def _go_to_student():
    """Remember the quick-find choice and clear the box."""
    st.session_state["goto_student"] = st.session_state.get("quick_find")
    st.session_state["quick_find"] = None


def setup(title):
    """Page settings, styles and the sidebar. Call this first on every page."""
    st.set_page_config(page_title=title + " · EduTrack", page_icon="🎓", layout="wide")
    st.markdown(CSS, unsafe_allow_html=True)
    with st.sidebar:
        st.markdown("### :material/school: " + config.INSTITUTION_NAME)
        st.caption("Education center administration")
        names = student_names()
        if names:
            st.selectbox("Find a student", list(names), index=None,
                         format_func=lambda sid: names.get(sid, str(sid)),
                         placeholder="Type a name or ID", key="quick_find",
                         on_change=_go_to_student)
        for group, links in NAV:
            if group:
                st.html('<div class="et-nav">' + group + "</div>")
            for path, label, icon in links:
                st.page_link(path, label=label, icon=f":material/{icon}:")
        st.caption("All CRM records are synthetic demonstration data.")
    target = st.session_state.pop("goto_student", None)
    if target:
        st.session_state["profile_student"] = target
        st.switch_page(PROFILE_PAGE)


def header(title, subtitle=""):
    """Page title with today's date, followed by any saved success message."""
    today = date.today().strftime("%a, %d %b %Y")
    st.html('<div class="et-header"><div><h1>' + escape(title) + "</h1><p>"
            + escape(subtitle) + '</p></div><div class="et-date">' + today + "</div></div>")
    if "flash" in st.session_state:
        st.success(st.session_state.pop("flash"))


def done(message):
    """Show a success message after the page reloads with fresh data."""
    st.session_state["flash"] = message
    st.rerun()


def money(value):
    return "{:,.0f}".format(value)


def percent(value):
    return "No data" if value is None or pd.isna(value) else "{:.1f}%".format(value)


def labels(frame, id_column, *columns):
    """{id: "id · text · text"} for use in a select box."""
    if frame.empty:
        return {}
    parts = [frame[c].astype(str) for c in (id_column, *columns)]
    text = parts[0].str.cat(parts[1:], sep=" · ")
    return dict(zip(frame[id_column], text))


def student_names(frame=None):
    frame = students.list_students() if frame is None else frame
    return labels(frame, "student_id", "full_name")


def pick(label, options, **kwargs):
    """Select box over {value: label}."""
    return st.selectbox(label, list(options),
                        format_func=lambda key: options.get(key, str(key)), **kwargs)


def search(frame, query, columns):
    """Rows where any of the columns contains the text (not case sensitive)."""
    query = str(query).strip().lower()
    if not query or frame.empty:
        return frame
    text = frame[columns[0]].astype(str).str.cat(
        [frame[c].astype(str) for c in columns[1:]], sep=" ")
    return frame[text.str.lower().str.contains(query, regex=False)]


def stat_cards(cards):
    """cards: list of (label, value, note, color)."""
    parts = []
    for label, value, note, color in cards:
        parts.append('<div class="et-stat" style="--accent:' + color + '"><div class="l">'
                     + escape(str(label)) + '</div><div class="v">' + escape(str(value))
                     + '</div><div class="n">' + escape(str(note)) + "</div></div>")
    style = "et-stats many" if len(cards) > 4 else "et-stats"
    st.html('<div class="et-stats-box"><div class="' + style + '" style="--cols:' + str(len(cards))
            + '">' + "".join(parts) + "</div></div>")


def fact_card(title, facts):
    """A titled card of (label, value) pairs."""
    parts = ["<div><span>" + escape(label) + "</span>" + escape(str(value) or "-") + "</div>"
             for label, value in facts]
    st.html('<div class="et-card"><h3>' + escape(title) + '</h3><div class="et-facts">'
            + "".join(parts) + "</div></div>")


def table(data, columns=None, limit=None, empty="Nothing to show.", **kwargs):
    """A table with readable titles, formatted money and percentage bars."""
    if data.empty:
        st.info(empty)
        return
    shown = data[columns] if columns else data
    total = len(shown)
    if limit and total > limit:
        shown = shown.head(limit)
    shown = shown.copy()
    config_map = {}
    for column in shown.columns:
        title = TITLES.get(column, str(column).replace("_", " ").capitalize())
        if column in PERCENT:
            shown[column] = pd.to_numeric(shown[column], errors="coerce")
            config_map[column] = st.column_config.ProgressColumn(
                title, min_value=0, max_value=100, format="%.0f%%")
        elif column in MONEY:
            shown[column] = pd.to_numeric(shown[column], errors="coerce")
            config_map[column] = st.column_config.NumberColumn(title, format="accounting")
        else:
            config_map[column] = st.column_config.Column(title)
    kwargs.setdefault("hide_index", True)
    st.dataframe(shown, column_config=config_map, width="stretch", **kwargs)
    if limit and total > limit:
        st.caption(f"Showing the first {limit:,} of {total:,} rows.")


def download(label, data, file_name):
    st.download_button(label, data.to_csv(index=False), file_name=file_name,
                       mime="text/csv", icon=":material/download:")


def _axes(width, height):
    """An empty Matplotlib figure in the shared style. Sizes are in screen units."""
    figure = Figure(figsize=(width, height / 100), layout="constrained")
    axes = figure.subplots()
    axes.spines[["top", "right"]].set_visible(False)
    axes.spines[["left", "bottom"]].set_color(GREY)
    axes.tick_params(colors="#4A5568", labelsize=9, length=0)
    axes.set_axisbelow(True)
    return figure, axes


def _number(value, _position=None):
    return "{:,.0f}".format(value) if float(value).is_integer() else "{:,.1f}".format(value)


def _finish(figure, axes, title):
    if title:
        axes.set_title(title, loc="left", fontsize=11, fontweight="bold",
                       color="#1F2933", pad=10)
    # shown as our own image: st.pyplot shrinks to a few pixels inside some layouts
    image = BytesIO()
    figure.savefig(image, format="png", dpi=180)
    st.html('<div class="et-chart"><img alt="' + escape(title or "Chart")
            + '" src="data:image/png;base64,'
            + b64encode(image.getvalue()).decode("ascii") + '"></div>')


def chart(data, x, ys, colors=None, ylabel="", ylim=None, kind="bar", stacked=False,
          title=None, height=300, half=False):
    """Bar, horizontal bar ("barh") or line chart drawn with Matplotlib.
    Use half=True when the chart sits in one of two columns."""
    if data.empty:
        st.info("No data for this chart yet.")
        return
    if x == "month":                       # "2026-03" reads better as "Mar 26"
        data = data.assign(month=pd.to_datetime(data["month"] + "-01"
                                                ).dt.strftime("%b %y"))
    colors = colors or [BLUE, GREEN, AMBER, TEAL]
    names = [str(value) for value in data[x]]
    places = list(range(len(names)))
    series = [(TITLES.get(c, str(c).replace("_", " ").capitalize()),
               pd.to_numeric(data[c], errors="coerce").fillna(0).tolist())
              for c in ys]
    figure, axes = _axes(6.2 if half else 11.5, height)
    few = len(names) * len(series) <= 24   # label the values when there is room

    if kind == "line":
        for number, (label, values) in enumerate(series):
            axes.plot(places, values, marker="o", linewidth=2, label=label,
                      color=colors[number % len(colors)])
        if len(series) == 1 and len(names) <= 14:
            for place, value in zip(places, series[0][1]):
                axes.annotate(_number(round(value)), (place, value), fontsize=8,
                              textcoords="offset points", xytext=(0, 7), ha="center")
        axes.margins(y=0.18)
        axes.set_ylim(bottom=0)
    else:
        horizontal = kind == "barh"
        draw = axes.barh if horizontal else axes.bar
        width = 0.7 if stacked else 0.8 / len(series)
        base = [0] * len(names)
        for number, (label, values) in enumerate(series):
            color = colors[number % len(colors)]
            if stacked:
                bars = draw(places, values, width, base, label=label, color=color)
                base = [low + value for low, value in zip(base, values)]
                axes.bar_label(bars, labels=[_number(round(v)) if v >= 8 else ""
                                             for v in values],
                               label_type="center", fontsize=8, color="white")
            else:
                shift = (number - (len(series) - 1) / 2) * width
                bars = draw([p + shift for p in places], values, width, label=label,
                            color=color)
                if few:
                    axes.bar_label(bars, labels=[_number(round(v, 1)) for v in values],
                                   fontsize=8, padding=2)
        if not stacked:
            axes.margins(**({"x": 0.08} if horizontal else {"y": 0.12}))

    if kind == "barh":
        axes.set_yticks(places, names)
        axes.invert_yaxis()
        axes.xaxis.grid(True, color="#E2E8F0")
        axes.xaxis.set_major_formatter(FuncFormatter(_number))
        axes.set_xlabel(ylabel, fontsize=9)
        if ylim:
            axes.set_xlim(ylim)
    else:
        longest = max(len(name) for name in names)
        crowded = len(names) * longest > (55 if half else 110)
        axes.set_xticks(places, names, rotation=30 if crowded else 0,
                        ha="right" if crowded else "center")
        axes.yaxis.grid(True, color="#E2E8F0")
        axes.yaxis.set_major_formatter(FuncFormatter(_number))
        axes.set_ylabel(ylabel, fontsize=9)
        if ylim:
            axes.set_ylim(ylim)
    if len(series) > 1:
        figure.legend(loc="outside lower center", ncols=len(series), frameon=False,
                      fontsize=9)
    _finish(figure, axes, title)


def box_chart(groups, colors, ylabel="", title=None, height=340, half=False):
    """Box plot. groups is {label: list of values}."""
    figure, axes = _axes(6.2 if half else 11.5, height)
    boxes = axes.boxplot(list(groups.values()), tick_labels=list(groups),
                         patch_artist=True, widths=0.55,
                         medianprops={"color": "#1F2933", "linewidth": 1.5})
    for box, color in zip(boxes["boxes"], colors):
        box.set_facecolor(color)
    axes.yaxis.grid(True, color="#E2E8F0")
    axes.set_ylabel(ylabel, fontsize=9)
    _finish(figure, axes, title)


def attendance_progress(title, sessions):
    """One numbered circle per recorded class. sessions: list of (date, status)."""
    colors = {"Present": BLUE, "Late": AMBER, "Absent": RED}
    circles = []
    for number, (day, status) in enumerate(sessions, start=1):
        circles.append('<div class="et-circle" style="background:' + colors.get(status, GREY)
                       + '" title="' + escape(day + ": " + status) + '">' + str(number)
                       + "</div>")
    counts = {key: sum(1 for _, s in sessions if s == key) for key in colors}
    legend = " &nbsp; ".join('<span style="color:' + colors[k] + '">●</span> ' + k + " "
                             + str(v) for k, v in counts.items())
    st.html('<div class="et-progress"><b>' + escape(title) + "</b>"
            + '<div class="et-circles">' + "".join(circles) + "</div>"
            + '<div class="et-legend">' + legend + "</div></div>")
