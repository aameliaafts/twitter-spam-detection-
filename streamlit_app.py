from pathlib import Path
import re
import streamlit as st
import streamlit.components.v1 as components
from app import app as flask_app

st.set_page_config(page_title="Twitter Spam Detection", layout="wide")

st.markdown(
    """
    <style>
    .block-container { padding-top: 0rem; padding-bottom: 0rem; max-width: 100%; }
    header, footer { visibility: hidden; }
    iframe { width: 100% !important; min-height: 95vh !important; }
    </style>
    """,
    unsafe_allow_html=True,
)

with flask_app.test_client() as client:
    res = client.get("/")
    html_content = res.data.decode("utf-8")

# Sisipkan semua file CSS & JS dari folder static langsung ke HTML
static_dir = Path("static")
if static_dir.exists():
    for css_file in static_dir.rglob("*.css"):
        css_text = css_file.read_text(encoding="utf-8", errors="ignore")
        html_content = html_content.replace(
            "</head>", f"<style>{css_text}</style></head>", 1
        )
    for js_file in static_dir.rglob("*.js"):
        js_text = js_file.read_text(encoding="utf-8", errors="ignore")
        html_content = html_content.replace(
            "</body>", f"<script>{js_text}</script></body>", 1
        )

components.html(html_content, height=950, scrolling=True)
