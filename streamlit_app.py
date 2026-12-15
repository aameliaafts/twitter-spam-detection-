from pathlib import Path
import joblib
import streamlit as st
import streamlit.components.v1 as components
from app import app as flask_app
from preprocessing import clean_for_model

st.set_page_config(
    page_title="Twitter Spam Detection",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
    .block-container {
        padding-top: 1rem !important;
        padding-bottom: 2rem !important;
        max-width: 1200px !important;
    }
    header, footer, #MainMenu { visibility: hidden; }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_resource
def load_pipeline():
  return joblib.load("spam_model.pkl")


model = load_pipeline()

# Tampilkan header & visual asli dari Flask HTML (tanpa scroll/tumpukan berlebih)
with flask_app.test_client() as client:
  res = client.get("/")
  html_content = res.data.decode("utf-8")

static_dir = Path("static")
if static_dir.exists():
  for css_file in static_dir.rglob("*.css"):
    css_text = css_file.read_text(encoding="utf-8", errors="ignore")
    html_content = html_content.replace(
        "</head>", f"<style>{css_text}</style></head>", 1
    )

# Hilangkan kata "undefined" jika muncul di HTML bawaan
html_content = html_content.replace("undefined", "0")

components.html(html_content, height=620, scrolling=False)

st.markdown("---")
st.subheader("🔍 Uji Deteksi Komentar Twitter (X)")

teks_input = st.text_area(
    "Masukkan atau tempel komentar tweet di sini:",
    height=110,
    placeholder="Contoh: FREE MONEY! Claim your $1000 reward right now 👉 https://bit.ly/free-cash-now",
)

if st.button("Deteksi Sekarang", type="primary"):
  if not teks_input.strip():
    st.warning("Silakan masukkan komentar terlebih dahulu.")
  else:
    teks_bersih = clean_for_model(teks_input)
    hasil = model.predict([teks_bersih])[0]

    st.markdown("### Hasil Analisis")
    st.write(f"**Prediksi:** `{hasil}`")

    if hasattr(model, "predict_proba"):
      probs = model.predict_proba([teks_bersih])[0]
      st.write(f"**Tingkat Keyakinan Tertinggi:** `{max(probs) * 100:.2f}%`")

    with st.expander("Lihat hasil preprocessing teks"):
      st.code(teks_bersih)
