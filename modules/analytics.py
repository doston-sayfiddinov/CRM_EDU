# Part A: loading, cleaning and summarising the public Kaggle data (xAPI-Edu-Data).
# Nothing here touches the CRM records.
import pandas as pd

NUMERIC = ["raisedhands", "VisITedResources", "AnnouncementsView", "Discussion"]
ORDER = ["Low", "Middle", "High"]
CLASS_NAMES = {"L": "Low", "M": "Middle", "H": "High"}

# Readable names for the columns, used on screen.
LABELS = {
    "gender": "Gender", "NationalITy": "Nationality", "PlaceofBirth": "Place of birth",
    "StageID": "School stage", "GradeID": "Grade", "SectionID": "Section",
    "Topic": "Subject", "Semester": "Semester", "Relation": "Responsible parent",
    "raisedhands": "Raised hands", "VisITedResources": "Visited resources",
    "AnnouncementsView": "Announcements viewed", "Discussion": "Discussion",
    "ParentAnsweringSurvey": "Parent answered survey",
    "ParentschoolSatisfaction": "Parent satisfaction",
    "StudentAbsenceDays": "Absence days", "Class": "Performance class",
}

# Variables compared with the performance class (research question 3).
CATEGORIES = ["StudentAbsenceDays", "Topic", "Relation", "ParentAnsweringSurvey",
              "ParentschoolSatisfaction", "gender", "GradeID", "Semester", "StageID"]
MIN_GROUP = 20        # smaller groups are too small to compare

# ---------- Cleaning rules ----------
COUNTRIES = {"KW": "Kuwait", "KuwaIT": "Kuwait", "lebanon": "Lebanon",
             "venzuela": "Venezuela", "Lybia": "Libya", "Tunis": "Tunisia",
             "SaudiArabia": "Saudi Arabia"}
RENAMES = {
    "gender": {"M": "Male", "F": "Female"},
    "NationalITy": COUNTRIES,
    "PlaceofBirth": COUNTRIES,
    "StageID": {"lowerlevel": "Lower level", "MiddleSchool": "Middle school",
                "HighSchool": "High school"},
    "Semester": {"F": "First", "S": "Second"},
    "Relation": {"Mum": "Mother"},
}
ALLOWED = {"Class": list(CLASS_NAMES), "StudentAbsenceDays": ["Under-7", "Above-7"]}

RULES = [
    "Spaces around column names and text values are removed.",
    "Rows that are exact copies of another row are removed; one copy is kept.",
    "The four activity columns must be numbers from 0 to 100. Class must be L, M or H, "
    "and absence days must be Under-7 or Above-7. Any other value counts as invalid.",
    "A row with a missing or invalid value is removed. No value is guessed or filled in.",
    "Spelling and short codes are standardized (see the table of label changes).",
    "Activity columns are stored as whole numbers. The engagement score is the average "
    "of the four activity columns.",
]


def clean(raw):
    """Apply the cleaning rules. Returns (clean data, report of what changed)."""
    df = raw.copy()
    df.columns = df.columns.str.strip()
    for column in df.columns:
        if not pd.api.types.is_numeric_dtype(df[column]):
            df[column] = df[column].str.strip()

    before = len(df)
    df = df.drop_duplicates()
    duplicates = before - len(df)

    missing = int(df.isna().sum().sum())
    for column in NUMERIC:
        values = pd.to_numeric(df[column], errors="coerce")
        df[column] = values.where(values.between(0, 100))
    for column, allowed in ALLOWED.items():
        df[column] = df[column].where(df[column].isin(allowed))
    invalid = int(df.isna().sum().sum()) - missing
    before = len(df)
    df = df.dropna()
    removed = before - len(df)

    changes = []
    for column, mapping in RENAMES.items():
        if column not in df.columns:
            continue
        for old, new in mapping.items():
            rows = int((df[column] == old).sum())
            if rows:
                changes.append({"Column": column, "Original value": old,
                                "New value": new, "Rows": rows})
        df = df.assign(**{column: df[column].replace(mapping)})

    df = df.astype({column: int for column in NUMERIC})
    df["ClassLabel"] = df["Class"].map(CLASS_NAMES)
    df["EngagementScore"] = df[NUMERIC].mean(axis=1)
    report = {
        "rows_raw": len(raw), "duplicates": duplicates, "missing": missing,
        "invalid": invalid, "rows_removed_invalid": removed, "rows_clean": len(df),
        "changes": pd.DataFrame(changes, columns=["Column", "Original value",
                                                  "New value", "Rows"]),
    }
    return df.reset_index(drop=True), report


def column_overview(raw):
    """One row per column of the file: type, missing values and distinct values."""
    rows = []
    for column in raw.columns:
        values = raw[column]
        numeric = pd.api.types.is_numeric_dtype(values)
        rows.append({"Column": column, "Meaning": LABELS.get(column.strip(), column),
                     "Type": "Number" if numeric else "Text",
                     "Missing": int(values.isna().sum()),
                     "Distinct values": int(values.nunique()),
                     "Example": str(values.iloc[0]) if len(values) else ""})
    return pd.DataFrame(rows)


# ---------- Summaries ----------
def frequency(df, column):
    """How many students have each value of a column, and what share that is."""
    counts = df[column].value_counts()
    return pd.DataFrame({LABELS.get(column, column): counts.index,
                         "Students": counts.values,
                         "Share (%)": (counts.values / len(df) * 100).round(1)})


def group_means(df):
    """Average activity and engagement score for each performance class."""
    means = df.groupby("ClassLabel")[NUMERIC + ["EngagementScore"]].mean()
    return means.reindex(ORDER).dropna(how="all").round(1)


def class_table(df, column):
    """Cross-tabulation: number of students per value and performance class."""
    table = pd.crosstab(df[column], df["ClassLabel"])
    return table.reindex(columns=ORDER, fill_value=0)


def class_shares(df, column):
    """The same cross-tabulation as percentages of each row."""
    table = class_table(df, column)
    return (table.div(table.sum(axis=1), axis=0) * 100).round(1)


def pattern_strength(df, min_group=MIN_GROUP):
    """For each variable: how far apart its groups are in their share of High-class
    students. Activity columns are split at the median. Largest gap first."""
    groups = {column: df[column] for column in CATEGORIES}
    for column in NUMERIC:
        high_half = df[column] >= df[column].median()
        groups[column] = high_half.map({True: "Median or higher", False: "Below median"})

    rows = []
    for column, values in groups.items():
        sizes = values.value_counts()
        usable = sorted(sizes[sizes >= min_group].index)
        if len(usable) < 2:
            continue
        high = ((df["ClassLabel"] == "High").groupby(values).mean() * 100)[usable]
        rows.append({
            "Variable": LABELS.get(column, column),
            "Highest group": high.idxmax(), "High share there (%)": round(high.max(), 1),
            "Lowest group": high.idxmin(), "High share here (%)": round(high.min(), 1),
            "Gap (points)": round(high.max() - high.min(), 1)})
    out = pd.DataFrame(rows, columns=["Variable", "Highest group", "High share there (%)",
                                      "Lowest group", "High share here (%)",
                                      "Gap (points)"])
    return out.sort_values("Gap (points)", ascending=False).reset_index(drop=True)
