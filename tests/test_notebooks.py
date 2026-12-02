# Run from the project root:  python -m tests.test_notebooks
from modules import notebooks


def run():
    books = notebooks.load_all()
    names = [book["name"] for book in books]
    assert names[0] == "kaggle_analysis" and len(names) == 12
    assert names[1].startswith("week02") and names[-1].startswith("week13")

    for book in books:
        code = [cell for cell in book["cells"] if cell["type"] == "code"]
        outputs = [kind for cell in code for kind, _ in cell["outputs"]]
        assert code and outputs, book["name"] + " has no saved results"
        assert "error" not in outputs, book["name"] + " contains an error"
        assert book["cells"][0]["type"] == "markdown" and book["title"] != book["name"]

    kinds = {kind for book in books for cell in book["cells"] for kind, _ in cell["outputs"]}
    assert kinds == {"text", "table", "picture", "plotly"}
    print("All weekly notebook tests passed.")


if __name__ == "__main__":
    run()
