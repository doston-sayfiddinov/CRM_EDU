# Reads the weekly Jupyter notebooks so the dashboard can show their results.
# The notebooks are only read here; they are run in Jupyter or VS Code.
import json

from modules import config

NOTEBOOK_DIR = config.DATA_DIR.parent / "notebooks"
PICTURE = "image/png"
PLOTLY = "application/vnd.plotly.v1+json"


def _text(value):
    """Notebook files store text either as one string or as a list of lines."""
    return "".join(value) if isinstance(value, list) else value


def _output(item):
    """One cell output as (kind, content), or None when there is nothing to show."""
    if item["output_type"] == "stream":
        return ("text", _text(item["text"]))
    if item["output_type"] == "error":
        return ("error", item.get("ename", "") + ": " + item.get("evalue", ""))
    data = item.get("data", {})
    if PLOTLY in data:
        return ("plotly", data[PLOTLY])
    if PICTURE in data:
        return ("picture", _text(data[PICTURE]).replace("\n", ""))
    if "text/html" in data:
        return ("table", _text(data["text/html"]))
    if "text/plain" in data:
        text = _text(data["text/plain"])
        return None if text.startswith(("<Figure", "<seaborn", "<matplotlib")) else ("text", text)
    return None


def read(path):
    """A notebook as its title and a list of cells."""
    with open(path, "r", encoding="utf-8") as infile:
        raw = json.load(infile)
    cells = []
    for cell in raw["cells"]:
        source = _text(cell["source"])
        if cell["cell_type"] == "markdown":
            cells.append({"type": "markdown", "source": source, "outputs": []})
        elif cell["cell_type"] == "code":
            outputs = [_output(item) for item in cell.get("outputs", [])]
            cells.append({"type": "code", "source": source,
                          "outputs": [output for output in outputs if output]})
    title = path.stem
    if cells and cells[0]["source"].startswith("# "):
        title = cells[0]["source"].splitlines()[0][2:].strip()
    return {"name": path.stem, "title": title, "cells": cells}


def load_all(folder=None):
    """Every notebook in the folder: the Kaggle study first, then the weeks in order."""
    paths = sorted((folder or NOTEBOOK_DIR).glob("*.ipynb"))
    paths.sort(key=lambda path: not path.stem.startswith("kaggle"))
    return [read(path) for path in paths]
