from pathlib import Path
import streamlit as st
import streamlit.components.v1 as components
from app import app as flask_app

st.set_page_config(
    page_title="Twitter Spam Detection",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
    .block-container {
        padding-top: 0 !important;
        padding-bottom: 0 !important;
        padding-left: 0 !important;
        padding-right: 0 !important;
        max-width: 100% !important;
    }
    header, footer, #MainMenu {
        display: none !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

with flask_app.test_client() as client:
  res = client.get("/")
  html_content = res.data.decode("utf-8")

static_dir = Path("static")
if static_dir.exists():
  for css_file in static_dir.rglob("*.css"):
    css_text = css_file.read_text(encoding="utf-8", errors="ignore")
    if "</head>" in html_content:
      html_content = html_content.replace(
          "</head>", f"<style>{css_text}</style></head>", 1
      )
    else:
      html_content = f"<style>{css_text}</style>" + html_content

components.html(html_content, height=820, scrolling=True)
