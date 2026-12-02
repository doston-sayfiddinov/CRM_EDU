# All file locations in one place.
# Paths are built from this file's location, so they work on any computer.
from pathlib import Path

INSTITUTION_NAME = "EduTrack Learning Center"    # the one center using this CRM

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
CRM_DIR = DATA_DIR / "crm"                       # Part B (CRM) files
SAMPLE_DIR = DATA_DIR / "sample"                 # synthetic dataset (CSV copy)
KAGGLE_PATH = DATA_DIR / "xAPI-Edu-Data.csv"     # Part A (Kaggle) file
