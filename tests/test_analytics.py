# The Kaggle cleaning rules and summaries (research questions).
# Run from the project root:  python -m tests.test_analytics
import pandas as pd

from modules import analytics, config


def run():
    raw = pd.read_csv(config.KAGGLE_PATH)
    data, report = analytics.clean(raw)

    # 480 records, 2 exact duplicates, nothing missing or invalid
    assert report["rows_raw"] == 480 and report["duplicates"] == 2
    assert report["missing"] == 0 and report["invalid"] == 0
    assert report["rows_clean"] == len(data) == 478

    # labels are standardized and every change is listed
    for column in ["NationalITy", "PlaceofBirth"]:
        assert not set(data[column]) & set(analytics.COUNTRIES)
        assert "Kuwait" in set(data[column])
    assert set(data["gender"]) == {"Male", "Female"}
    assert set(data["Semester"]) == {"First", "Second"}
    assert "Lower level" in set(data["StageID"])
    changes = report["changes"]
    assert changes.loc[changes["Original value"] == "venzuela", "Rows"].sum() == 2

    # invalid and missing values are removed, never guessed
    bad = raw.head(5).astype({"raisedhands": float})
    bad.loc[0, "raisedhands"] = 150
    bad.loc[1, "Class"] = "X"
    bad.loc[2, "Topic"] = None
    cleaned, small = analytics.clean(bad)
    assert small["missing"] == 1 and small["invalid"] == 2
    assert small["rows_removed_invalid"] == 3 and len(cleaned) == 2

    # research question 1: higher classes are more engaged
    means = analytics.group_means(data)["EngagementScore"]
    assert list(means.index) == analytics.ORDER and means.is_monotonic_increasing

    # research question 2: absence categories
    shares = analytics.class_shares(data, "StudentAbsenceDays")
    assert shares.loc["Above-7", "Low"] > 55 > 10 > shares.loc["Under-7", "Low"]
    assert analytics.class_table(data, "StudentAbsenceDays").to_numpy().sum() == 478

    # research question 3: variables ranked by how much their groups differ
    strength = analytics.pattern_strength(data)
    assert strength.loc[0, "Variable"] == "Absence days"
    assert strength["Gap (points)"].is_monotonic_decreasing
    assert {"Parent satisfaction", "School stage", "Grade", "Subject"} <= set(
        strength["Variable"])
    assert analytics.pattern_strength(data.head(10)).empty

    counts = analytics.frequency(data, "ClassLabel")
    assert counts["Students"].sum() == 478
    assert len(analytics.column_overview(raw)) == 17

    print("All analytics tests passed.")


if __name__ == "__main__":
    run()
