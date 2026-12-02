# Weekly analysis: shows the results saved in the Jupyter notebooks (folder notebooks/).
import json

import streamlit as st
import streamlit.components.v1 as components

from components import ui
from modules import notebooks

ui.setup("Weekly analysis")
ui.header("Weekly analysis", "Class topics, week by week, applied to the center's data and "
          "the Kaggle study data.")

books = notebooks.load_all()
if not books:
    st.info("No notebooks were found in the notebooks folder.")
    st.stop()

left, right = st.columns([3, 1], vertical_alignment="bottom")
book = left.selectbox("Notebook", books, format_func=lambda item: item["title"])
show_code = right.toggle("Show code", value=True)


def plotly_chart(figure):
    """Interactive Plotly figure, drawn in the browser."""
    spec = json.dumps({"data": figure.get("data", []), "layout": figure.get("layout", {})})
    components.html(
        '<script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>'
        '<div id="chart" style="font-family:sans-serif">The interactive chart needs an '
        "internet connection.</div>"
        "<script>const spec = " + spec.replace("</", "<\\/") + ";"
        "if (window.Plotly) { const box = document.getElementById('chart'); "
        "box.textContent = ''; Plotly.newPlot(box, spec.data, "
        "Object.assign(spec.layout, {height: 440}), {responsive: true}); }</script>",
        height=460)


def show(kind, content):
    if kind == "text":
        st.code(content.rstrip(), language=None)
    elif kind == "table":
        st.html('<div class="et-table">' + content + "</div>")
    elif kind == "picture":
        st.html('<div class="et-chart et-figure"><img alt="Chart" src="data:image/png;base64,'
                + content + '"></div>')
    elif kind == "plotly":
        plotly_chart(content)
    else:
        st.error(content)


for number, cell in enumerate(book["cells"]):
    if cell["type"] == "markdown":
        lines = cell["source"].splitlines()
        if number == 0 and lines and lines[0].startswith("# "):
            lines = lines[1:]                     # the title is in the selector
        # smaller headings than in Jupyter
        st.markdown("\n".join("##" + line if line.startswith("#") else line
                              for line in lines))
        continue
    if show_code:
        st.code(cell["source"], language="python")
    for kind, content in cell["outputs"]:
        show(kind, content)
