import streamlit as st
import streamlit.components.v1 as components
from app import app as flask_app

st.set_page_config(page_title="Twitter Spam Detection", layout="wide")

st.markdown(
    """
    <style>
    .block-container { padding-top: 0.5rem; padding-bottom: 0rem; max-width: 100%; }
    header, footer { visibility: hidden; }
    </style>
    """,
    unsafe_allow_html=True,
)

with flask_app.test_client() as client:
    res = client.get("/")
    html_content = res.data.decode("utf-8")

components.html(html_content, height=900, scrolling=True)
