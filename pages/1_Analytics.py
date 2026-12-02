# Part A: data analytics on the public Kaggle xAPI-Edu-Data set.
# This page uses ONLY the Kaggle data, never the center's records.
import pandas as pd
import streamlit as st

from components import ui
from modules import analytics, config

ui.setup("Data analytics")

CLASS_COLORS = [ui.AMBER, ui.BLUE, ui.GREEN]          # Low, Middle, High


@st.cache_data
def load_data(path):
    """The raw file, the cleaned data and a report of what cleaning changed."""
    raw = pd.read_csv(path)
    cleaned, report = analytics.clean(raw)
    return raw, cleaned, report


def label(column):
    return analytics.LABELS.get(column, "Performance class")


def percent_text(value):
    return format(value, ".1f") + "%"


ui.header("Data analytics", "Public Kaggle study data (xAPI-Edu-Data), kept separate "
          "from the center's records.")

if not config.KAGGLE_PATH.exists():
    st.error("Data file not found: " + str(config.KAGGLE_PATH))
    st.stop()

raw, df_all, report = load_data(config.KAGGLE_PATH)

# ---------- Filters ----------
with st.expander("Filters", icon=":material/filter_alt:"):
    columns = st.columns([3, 1, 1, 1.4])
    chosen = {}
    for column, name in zip(columns, ["Topic", "Semester", "gender", "StageID"]):
        options = sorted(df_all[name].unique())
        chosen[name] = column.multiselect(label(name), options, default=options)

df = df_all
for name, values in chosen.items():
    df = df[df[name].isin(values)]

if df.empty:
    st.warning("No students match these filters. Please select more options.")
    st.stop()

ui.stat_cards([
    ("Records in the file", report["rows_raw"], "{} columns".format(raw.shape[1]),
     ui.BLUE),
    ("Duplicates removed", report["duplicates"],
     "{} records remain".format(report["rows_clean"]), ui.AMBER),
    ("Missing or invalid", report["missing"] + report["invalid"], "Values in the file",
     ui.GREEN),
    ("Students shown", len(df), "of {} after cleaning".format(len(df_all)), ui.TEAL),
])
st.caption("All findings are associations in this dataset. They do not prove that one "
           "thing causes another.")

tab_clean, tab_stats, tab_q1, tab_q2, tab_q3, tab_limits = st.tabs(
    ["Data and cleaning", "Statistics", "Q1 Engagement", "Q2 Absence", "Q3 Patterns",
     "Limitations"])

with tab_clean:
    st.subheader("Cleaning rules")
    st.markdown("\n".join("{}. {}".format(n, rule)
                          for n, rule in enumerate(analytics.RULES, start=1)))
    st.write("Result: {} records, {} duplicate rows removed, {} rows removed for missing "
             "or invalid values, {} records used.".format(
                 report["rows_raw"], report["duplicates"],
                 report["rows_removed_invalid"], report["rows_clean"]))
    st.markdown("**Label changes**")
    ui.table(report["changes"], empty="No labels needed changes.")
    st.markdown("**Columns in the file**")
    ui.table(analytics.column_overview(raw), height=390)
    st.markdown("**Cleaned data (first 20 rows of the selection)**")
    ui.table(df.head(20).rename(columns={"ClassLabel": "Class name",
                                         "EngagementScore": "Engagement score"}))
    ui.download("Download cleaned data (CSV)", df, "xapi_cleaned.csv")

with tab_stats:
    st.subheader("Descriptive statistics")
    described = df[analytics.NUMERIC + ["EngagementScore"]].describe().round(2)
    described = described.rename(columns={**analytics.LABELS,
                                          "EngagementScore": "Engagement score"})
    st.dataframe(described, width="stretch")

    st.subheader("Frequency counts")
    options = ["ClassLabel", *analytics.CATEGORIES, "NationalITy", "PlaceofBirth",
               "SectionID"]
    picked = st.selectbox("Variable", options, format_func=label)
    counts = analytics.frequency(df, picked).rename(
        columns={picked: label(picked)})
    left, right = st.columns(2)
    with left:
        ui.table(counts, height=min(340, 38 + 35 * len(counts)))
    with right:
        ui.chart(counts.head(15), label(picked), ["Students"], title="Students per value",
                 height=340, half=True)

    st.subheader("Grouped summary: averages by performance class")
    means = analytics.group_means(df).rename(
        columns={**analytics.LABELS, "EngagementScore": "Engagement score"})
    st.dataframe(means.rename_axis("Performance class"), width="stretch")

with tab_q1:
    st.subheader("How is student engagement associated with performance class?")
    means = analytics.group_means(df)
    bars = means[analytics.NUMERIC].rename(columns=analytics.LABELS)
    ui.chart(bars.rename_axis("Performance class").reset_index(), "Performance class",
             list(bars.columns), ylabel="Average (0 to 100)",
             title="Average activity by performance class", height=340)
    groups = {name: df.loc[df["ClassLabel"] == name, "EngagementScore"].tolist()
              for name in analytics.ORDER}
    ui.box_chart({name: values for name, values in groups.items() if values},
                 [color for name, color in zip(analytics.ORDER, CLASS_COLORS)
                  if groups[name]],
                 ylabel="Engagement score", title="Spread of the engagement score")
    summary = ", ".join("{}: {:.1f}".format(name, value)
                        for name, value in means["EngagementScore"].items())
    st.write("Finding: the average engagement score by class is " + summary + ".")
    if "High" in means.index and "Low" in means.index:
        gap = means.loc["High", "EngagementScore"] - means.loc["Low", "EngagementScore"]
        st.write("High-class students score {:.1f} points {} than Low-class students, so "
                 "engagement is associated with performance class.".format(
                     abs(gap), "higher" if gap >= 0 else "lower"))

with tab_q2:
    st.subheader("How does performance differ across absence categories?")
    shares = analytics.class_shares(df, "StudentAbsenceDays")
    ui.chart(shares.rename_axis("Absence days").reset_index(), "Absence days",
             analytics.ORDER, CLASS_COLORS, "Share (%)", [0, 100], stacked=True,
             title="Performance class by absence category (%)", height=340)
    st.markdown("**Cross-tabulation (number of students)**")
    st.dataframe(analytics.class_table(df, "StudentAbsenceDays").rename_axis(
        "Absence days"), width="stretch")
    st.write("Finding: " + " ".join(
        "In the {} group, {} are High class and {} are Low class.".format(
            group, percent_text(row["High"]), percent_text(row["Low"]))
        for group, row in shares.iterrows()))

with tab_q3:
    st.subheader("Which variables show noticeable patterns in student performance?")
    strength = analytics.pattern_strength(df)
    if strength.empty:
        st.info("This selection is too small to compare groups.")
    else:
        ui.chart(strength, "Variable", ["Gap (points)"], [ui.BLUE],
                 "Gap in High-class share (points)", kind="barh",
                 title="How far apart the groups are", height=460)
        st.dataframe(strength, width="stretch", hide_index=True)
        top = ", ".join("{} ({:.1f} points)".format(row["Variable"], row["Gap (points)"])
                        for _, row in strength.head(3).iterrows())
        st.write("Finding: the largest differences in this selection are for " + top + ".")
    st.caption("Gap = highest minus lowest share of High-class students among the groups "
               "of a variable. Activity columns are split at their median. Groups with "
               "fewer than {} students are left out.".format(analytics.MIN_GROUP))

    st.subheader("Look at one variable")
    one = st.selectbox("Variable to compare", analytics.CATEGORIES, format_func=label,
                       index=analytics.CATEGORIES.index("Topic"))
    shares = analytics.class_shares(df, one)
    ui.chart(shares.rename_axis(label(one)).reset_index(), label(one), analytics.ORDER,
             CLASS_COLORS, "Share (%)", [0, 100], stacked=True,
             title="Performance class by " + label(one).lower() + " (%)", height=360)
    st.markdown("**Cross-tabulation (number of students)**")
    st.dataframe(analytics.class_table(df, one).rename_axis(label(one)), width="stretch")

with tab_limits:
    st.subheader("Limitations")
    st.write("- Only {} records, so results may not apply to other schools or education "
             "centers.\n"
             "- Absence is a category (under 7 days, or 7 and above), not an exact "
             "attendance rate.\n"
             "- Small groups give unstable percentages, and variables with many groups, "
             "such as subject, tend to show larger gaps.\n"
             "- The analysis is descriptive. It shows associations, not causes.".format(
                 report["rows_clean"]))
