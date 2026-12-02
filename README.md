# EduTrack CRM

**An interactive education center management and data analytics system using Python**

Term project for *Basic Programming and Practice* (Team 9).

![EduTrack dashboard](docs/dashboard.jpg)

## Overview

An education center keeps records of students, courses, enrollments, attendance and payments. When these records are spread over separate files, it is hard to see who is missing classes, which invoices are late and which courses are full.

This project has two parts:

| Part | What it is |
| --- | --- |
| **A. Data analysis** | A pandas analysis of a public student performance dataset (Kaggle, 480 students). It answers three research questions. |
| **B. Education center CRM** | A Streamlit web application for the staff of one education center: manage records, see warnings, build reports. It uses synthetic (made-up) data. |

The Jupyter notebooks in `notebooks/` apply the topics of each class week to the same data, and the application shows them on its **Weekly analysis** page.

## Features

- **Dashboard:** totals, monthly charts, department summary and items that need attention
- **Records:** add, search, edit and delete students and courses, with input checks
- **Enrollment:** seat limits, automatic waitlist, complete and drop
- **Attendance:** mark and correct attendance for each class session
- **Payments:** invoices, partial payments, balances and overdue fees
- **Student profile:** everything about one student on one page
- **Reports:** filter by department, course and dates, then download CSV
- **Data analytics:** cleaning, statistics and charts for the Kaggle dataset
- **Weekly analysis:** every notebook with its code, tables and charts

## Quick start

Requires Python 3.9 or newer.

### Run the application

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Open http://localhost:8501. In VS Code you can also open `run.py` and press **Run**.

The CRM starts empty. Press **Load sample data** on the Dashboard to fill it with the synthetic records. Existing records are never overwritten.

### Run the notebooks

```bash
python -m pip install -r notebooks/requirements.txt
```

Open a file from `notebooks/` in VS Code or Jupyter, select the Python environment and choose **Run All**. Files created by the notebooks go to `notebooks/output/`. In week 7, set `RUN_TURTLE = True` to open the turtle window (needs `tkinter`).

## Project structure

```
.
├── app.py          Dashboard (main page)
├── run.py          Starts the application from VS Code
├── pages/          The other screens
├── components/     Shared layout, tables and charts
├── modules/        Business rules, reports, analytics and CSV storage
├── notebooks/      Weekly notebooks and the Kaggle study
├── data/           Kaggle file, synthetic sample data, practice files
├── docs/           Screenshot used in this README
├── tests/          Automated checks
└── requirements.txt
```

`data/crm/` holds the center's records. It is created when you run the application and is not stored in git.

## Screens

| File | Purpose |
| --- | --- |
| `app.py` | Dashboard: totals, monthly charts, department summary, items needing attention |
| `pages/1_Analytics.py` | Kaggle study: cleaning, statistics, research questions, limitations |
| `pages/2_Students.py` | Add, search, update and delete students |
| `pages/3_Courses.py` | Add, update and delete courses |
| `pages/4_Enrollments.py` | Enroll, complete, drop and waitlist |
| `pages/5_Attendance.py` | Mark and correct attendance |
| `pages/6_Payments.py` | Invoices, payments and balances |
| `pages/7_Student_Profile.py` | Everything about one student |
| `pages/8_Reports.py` | Reports with filters and CSV download |
| `pages/9_Weekly_Analysis.py` | Each notebook with its code, tables and charts |

<details>
<summary>Modules (<code>modules/</code>)</summary>

| File | Purpose |
| --- | --- |
| `config.py` | Folder paths and shared settings |
| `schema.py` | The columns of every table |
| `storage.py` | Reads and writes the CSV files and creates ID numbers |
| `validation.py` | Checks input values |
| `activity_log.py` | Records what was changed |
| `students.py`, `courses.py` | Student and course rules |
| `enrollments.py` | Seats, waitlist and enrollment status |
| `attendance.py` | Attendance records and rates |
| `payments.py` | Invoices, payments and overdue balances |
| `profile.py` | One student's summary and the at-risk list |
| `dashboard.py` | Numbers and chart data for the Dashboard |
| `reports.py` | Report tables and filters |
| `analytics.py` | Cleaning and summaries of the Kaggle data |
| `notebooks.py` | Reads the notebooks for the Weekly analysis page |
| `sample_data.py` | Generates the synthetic dataset |
| `practice_data.py` | Makes the files with problems used for cleaning practice |

</details>

## Weekly notebooks

| Notebook | Class topics | What it does with the data |
| --- | --- | --- |
| `week02_strings_and_lists` | Formatting, lists, tuples, sorting | Ranked report of students per course |
| `week03_loops` | `while` loops, totals, min and max, search flag | Course fees, course search, collection target |
| `week04_functions_and_files` | Functions, `main()`, text files | Attendance-rate functions, course report file |
| `week05_sets_and_statistics` | Sets, `lambda`, mean, median, deviation | Students in two departments, score statistics |
| `week06_dictionaries` | Dictionaries, `pickle`, `try`/`except`, `random` | Students per city, course catalogue |
| `week07_turtle_and_pandas` | `turtle`, first steps with pandas | Bar chart function, student table |
| `week09_groupby_and_dates` | `groupby`, dates, export | Scores by department, student ages |
| `week10_cleaning_missing_data` | Missing values and cleaning | Cleans the raw student export |
| `week11_concat_and_merge` | `concat`, `merge` | Joins monthly files and tables |
| `week12_matplotlib` | Matplotlib charts | Money, scores and attendance |
| `week13_seaborn_and_plotly` | Seaborn, Plotly Express | Statistical and interactive charts |
| `kaggle_analysis` | All of the above | Cleaning and the three research questions |

## Data

| Location | Description |
| --- | --- |
| `data/xAPI-Edu-Data.csv` | Public Kaggle dataset: 480 students, 17 variables. Never modified. |
| `data/sample/` | Synthetic records: 1,500 students, 48 courses, 3,064 enrollments, 33,548 attendance records, 2,840 invoices (see its README) |
| `data/practice/` | Copies of the sample data with missing values, duplicates and gaps, used for cleaning exercises (see its README) |

All records of the education center are made up. Attendance and scores in them are linked on purpose, so patterns there are not real findings.

Regenerate the data:

```bash
python -m modules.sample_data           # rewrite data/sample/ for today's date
python -m modules.sample_data --load    # also fill an empty CRM
python -m modules.practice_data         # rewrite data/practice/
```

### Cleaning rules for the Kaggle data

1. Remove spaces around column names and text values.
2. Remove exact duplicate rows (2 found, 478 records remain).
3. Check that the activity columns are numbers from 0 to 100 and that class and absence values are allowed ones.
4. Remove rows with a missing or invalid value (none found). Nothing is guessed or filled in.
5. Standardize spelling and short codes, for example `KW` and `KuwaIT` become `Kuwait`.
6. Add the engagement score: the average of the four activity columns.

## Main rules of the CRM

- A record that other records depend on cannot be deleted. Change its status instead.
- A full course puts new enrollments on a waitlist. A freed seat goes to the student who waited longest.
- Attendance rate = (Present + Late) / recorded sessions.
- A student is **at risk** with attendance below 70% after at least 3 sessions, or with an overdue balance.
- Amounts have no currency symbol. Monthly revenue counts each invoice in the month of its latest payment.

## Results of the Kaggle analysis (478 students)

| Research question | Result |
| --- | --- |
| Is higher engagement associated with higher performance? | Yes. Average engagement score: Low class 20.5, Middle class 48.6, High class 64.0. |
| How do performance classes differ across absence groups? | Among students absent 7 days or more, 60.3% are in the Low class and 2.1% in the High class. With fewer than 7 days, 3.8% are Low and 47.8% are High. |
| Which variables show noticeable patterns? | The share of High-class students differs most by absence days (45.6 points), raised hands (41.7) and visited resources (38.6). Semester (8.8) and school stage (5.4) differ least. |

These are associations in descriptive statistics. They do not show cause and effect.

## Tests

Run one test module, where `<name>` is `foundation`, `students`, `courses`, `enrollments`, `attendance`, `payments`, `profile`, `dashboard`, `sample_data`, `rules`, `analytics`, `reports` or `notebooks`:

```bash
python -m tests.test_<name>
```

Run all of them:

```bash
for t in tests/test_*.py; do python -m tests.$(basename "$t" .py); done
```

## Limitations

- The Kaggle data has only 478 clean records, and absence is recorded as two groups.
- The center's records are synthetic.
- Records are stored in CSV files and the application has no user login.
- If the application is hosted online, saved changes may be lost when it restarts.
- The interactive Plotly charts on the Weekly analysis page load plotly.js from the internet.

## Data source

Students' Academic Performance Dataset (xAPI-Edu-Data), Kaggle: https://www.kaggle.com/aljarah/xAPI-Edu-Data
