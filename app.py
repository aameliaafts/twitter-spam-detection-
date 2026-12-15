"""Twitter Spam Detection - identifikasi & klasifikasi spam pada kolom komentar Twitter (X).

Menggunakan model Machine Learning yang sudah dilatih (spam_model.pkl) untuk
mengklasifikasikan komentar Twitter sebagai Spam atau Non-Spam. Tidak ada training ulang.

Jalankan dengan:  python app.py
"""
import logging
import re
import os
import secrets
import sqlite3
import warnings
from datetime import datetime, timedelta, timezone
from pathlib import Path

import joblib
from flask import Flask, g, jsonify, render_template, request
from markupsafe import Markup

from preprocessing import MODES, clean_for_model, describe_signals

# --------------------------------------------------------------------------
# Konfigurasi
# --------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = Path(os.environ.get("MODEL_PATH", BASE_DIR / "spam_model.pkl"))
DATABASE_PATH = Path(os.environ.get("DATABASE_PATH", BASE_DIR / "database.db"))

MAX_MESSAGE_LENGTH = int(os.environ.get("MAX_COMMENT_LENGTH", "500"))  # batas panjang komentar (karakter)
# "raw": teks apa adanya ke model (sesuai model sekarang). "twitter": pembersihan khusus Twitter,
# hanya aman dipakai jika model dilatih dengan pembersihan yang sama (lihat preprocessing.py).
TEXT_PREPROCESSING = os.environ.get("TEXT_PREPROCESSING", "raw").lower()
if TEXT_PREPROCESSING not in MODES:
    TEXT_PREPROCESSING = "raw"
DEFAULT_PAGE_SIZE = 10      # jumlah baris riwayat per halaman
ACTIVITY_DAYS = 14          # rentang grafik aktivitas pada dashboard

# Informasi pengembang (halaman Tentang) - silakan edit sesuai kebutuhan.
DEVELOPER = {
    "name": "Three Amelia Firmaningtias",
    "role": "Mahasiswa / Developer",
    "institution": "Universitas Muhammadiyah Kotabumi",
    "email": "threeameliafirmaningtias@gmail.com",
    "github": "https://github.com/aameliaafts",
}

# Metadata model. File .pkl tidak menyimpan nama dataset maupun hasil evaluasi,
# jadi bagian ini diisi manual. Isi METRICS HANYA dengan angka dari evaluasi
# di notebook Colab Anda, contoh:
# METRICS = {"Akurasi": "97.1%", "Precision (SPAM)": "...", "Recall (SPAM)": "...", "F1-score (SPAM)": "..."}
MODEL_META = {
    "dataset": "Belum dicantumkan (isi sesuai dataset komentar Twitter yang Anda gunakan)",
    "trained_on": "Google Colab",
}
METRICS = {}

EXPLANATIONS = {
    "SPAM": (
        "Pola kata dalam komentar ini lebih mirip dengan komentar spam yang dipelajari model "
        "saat pelatihan. Berhati-hatilah terhadap tautan mencurigakan, ajakan klik, giveaway "
        "palsu, atau permintaan data pribadi."
    ),
    "NON_SPAM": (
        "Pola kata dalam komentar ini lebih mirip dengan komentar biasa yang dipelajari model "
        "saat pelatihan. Tetap waspada bila akun pengirim tidak dikenal, karena model dapat keliru."
    ),
}

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("twitter-spam")

# --------------------------------------------------------------------------
# Ikon (satu sumber untuk template Jinja dan JavaScript) - gaya Lucide
# --------------------------------------------------------------------------
ICON_PATHS = {
    "shield": '<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"/><path d="m9 12 2 2 4-4"/>',
    "dashboard": '<rect width="7" height="9" x="3" y="3" rx="1"/><rect width="7" height="5" x="14" y="3" rx="1"/><rect width="7" height="9" x="14" y="12" rx="1"/><rect width="7" height="5" x="3" y="16" rx="1"/>',
    "scan": '<path d="M3 7V5a2 2 0 0 1 2-2h2"/><path d="M17 3h2a2 2 0 0 1 2 2v2"/><path d="M21 17v2a2 2 0 0 1-2 2h-2"/><path d="M7 21H5a2 2 0 0 1-2-2v-2"/><circle cx="12" cy="12" r="3"/><path d="m16 16-1.9-1.9"/>',
    "history": '<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/><path d="M12 7v5l4 2"/>',
    "cpu": '<rect width="16" height="16" x="4" y="4" rx="2"/><rect width="6" height="6" x="9" y="9" rx="1"/><path d="M15 2v2M15 20v2M2 15h2M2 9h2M20 15h2M20 9h2M9 2v2M9 20v2"/>',
    "info": '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/>',
    "trash": '<path d="M3 6h18"/><path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6"/><path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/>',
    "alert": '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3"/><path d="M12 9v4M12 17h.01"/>',
    "check": '<circle cx="12" cy="12" r="10"/><path d="m9 12 2 2 4-4"/>',
    "eye": '<path d="M2.06 12.35a1 1 0 0 1 0-.7 10.75 10.75 0 0 1 19.88 0 1 1 0 0 1 0 .7 10.75 10.75 0 0 1-19.88 0"/><circle cx="12" cy="12" r="3"/>',
    "send": '<path d="M14.54 21.69a.5.5 0 0 0 .93-.03l6.5-19a.5.5 0 0 0-.64-.64l-19 6.5a.5.5 0 0 0-.03.93l7.93 3.18a2 2 0 0 1 1.11 1.11z"/><path d="m21.85 2.15-10.94 10.94"/>',
    "x": '<path d="M18 6 6 18M6 6l12 12"/>',
    "menu": '<path d="M4 6h18M4 12h18M4 18h18"/>',
    "message": '<path d="M22 17a2 2 0 0 1-2 2H6.83a2 2 0 0 0-1.42.59L2.7 22.3a.71.71 0 0 1-1.2-.5V5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2z"/>',
    "percent": '<path d="M19 5 5 19"/><circle cx="6.5" cy="6.5" r="2.5"/><circle cx="17.5" cy="17.5" r="2.5"/>',
    "activity": '<path d="M22 12h-2.48a2 2 0 0 0-1.93 1.46l-2.35 8.36a.25.25 0 0 1-.48 0L9.24 2.18a.25.25 0 0 0-.48 0l-2.35 8.36A2 2 0 0 1 4.49 12H2"/>',
    "arrow-right": '<path d="M5 12h14M12 5l7 7-7 7"/>',
    "arrow-left": '<path d="M19 12H5M12 19l-7-7 7-7"/>',
    "chevron-left": '<path d="m15 18-6-6 6-6"/>',
    "chevron-right": '<path d="m9 18 6-6-6-6"/>',
    "search": '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
    "database": '<ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5V19A9 3 0 0 0 21 19V5"/><path d="M3 12A9 3 0 0 0 21 12"/>',
    "clock": '<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>',
    "inbox": '<path d="M22 12h-6l-2 3h-4l-2-3H2"/><path d="M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z"/>',
    "user": '<path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>',
    "code": '<path d="m16 18 6-6-6-6M8 6l-6 6 6 6"/>',
    "zap": '<path d="M4 14a1 1 0 0 1-.78-1.63l9.9-10.2a.5.5 0 0 1 .86.46l-1.92 6.02A1 1 0 0 0 13 10h7a1 1 0 0 1 .78 1.63l-9.9 10.2a.5.5 0 0 1-.86-.46l1.92-6.02A1 1 0 0 0 11 14z"/>',
    "mail": '<rect width="20" height="16" x="2" y="4" rx="2"/><path d="m22 7-8.97 5.7a1.94 1.94 0 0 1-2.06 0L2 7"/>',
    "refresh": '<path d="M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8"/><path d="M21 3v5h-5"/><path d="M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16"/><path d="M8 16H3v5"/>',
}


def icon_svg(name, css_class=""):
    paths = ICON_PATHS.get(name, "")
    return Markup(
        '<svg class="icon %s" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">%s</svg>'
        % (css_class, paths)
    )


# --------------------------------------------------------------------------
# Model Machine Learning
# --------------------------------------------------------------------------
class SpamModel:
    """Pembungkus model hasil pelatihan (pipeline scikit-learn dari spam_model.pkl)."""

    def __init__(self, path):
        self.path = Path(path)
        self.pipeline = None
        self.error = None
        self.load_warnings = []
        self.classes = []
        self.spam_class = None
        self.nonspam_class = None
        self.info = {}
        self.load()

    @staticmethod
    def _label_of(cls):
        value = re.sub(r"[\s_\-]+", "", str(cls).strip().lower())
        if value in ("1", "spam", "true"):
            return "SPAM"
        if value in ("0", "nonspam", "notspam", "bukanspam", "ham", "false"):
            return "NON_SPAM"
        return None

    def load(self):
        if not self.path.exists():
            self.error = (
                "File model 'spam_model.pkl' tidak ditemukan. Letakkan file tersebut di folder "
                "utama project (sejajar dengan app.py), lalu jalankan ulang aplikasi."
            )
            log.error("Model tidak ditemukan di %s", self.path)
            return
        try:
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                pipeline = joblib.load(self.path)
            self.load_warnings = [str(w.message) for w in caught]
        except Exception:  # noqa: BLE001 - tampilkan pesan ramah, detail masuk log
            log.exception("Gagal memuat model")
            self.error = (
                "Model gagal dimuat. Pastikan file spam_model.pkl valid dan versi scikit-learn "
                "sesuai dengan requirements.txt."
            )
            return

        if not hasattr(pipeline, "predict"):
            self.error = "File model tidak berisi estimator scikit-learn yang dapat memprediksi."
            return

        classes = [c.item() if hasattr(c, "item") else c for c in getattr(pipeline, "classes_", [])]
        labels = [self._label_of(c) for c in classes]
        if sorted(l or "" for l in labels) != ["NON_SPAM", "SPAM"]:
            self.error = "Kelas pada model tidak dikenali (diharapkan 0/1 atau spam/non-spam): %r" % (classes,)
            return

        self.pipeline = pipeline
        self.classes = classes
        self.spam_class = classes[labels.index("SPAM")]
        self.nonspam_class = classes[labels.index("NON_SPAM")]
        self.info = self._describe()
        log.info("Model dimuat: %s", type(pipeline).__name__)

    # -- informasi model (semua dibaca dari file model, bukan ditulis manual) --
    def _describe(self):
        p = self.pipeline
        info = {
            "type": type(p).__name__,
            "steps": [],
            "classes": [
                {"value": c, "label": self._label_of(c)} for c in self.classes
            ],
            "has_proba": hasattr(p, "predict_proba"),
            "vocab_size": None,
            "class_counts": None,
            "alpha": None,
            "vectorizer_params": {},
        }
        try:
            steps = getattr(p, "steps", [("model", p)])
            info["steps"] = [{"name": n, "cls": type(s).__name__} for n, s in steps]
            clf = steps[-1][1]
            info["classifier"] = type(clf).__name__
            info["alpha"] = getattr(clf, "alpha", None)
            counts = getattr(clf, "class_count_", None)
            if counts is not None:
                info["class_counts"] = {
                    self._label_of(c): int(n) for c, n in zip(self.classes, counts)
                }
            for _, step in steps[:-1]:
                if hasattr(step, "vocabulary_"):
                    info["vectorizer"] = type(step).__name__
                    info["vocab_size"] = len(step.vocabulary_)
                    params = step.get_params()
                    for key in ("lowercase", "stop_words", "ngram_range", "max_features",
                                "min_df", "max_df", "norm", "use_idf", "sublinear_tf",
                                "token_pattern"):
                        if key in params:
                            info["vectorizer_params"][key] = params[key]
        except Exception:  # noqa: BLE001
            log.exception("Gagal membaca detail model")
        return info

    @property
    def ready(self):
        return self.pipeline is not None

    def predict(self, text):
        """Kembalikan dict: label, prob_spam, prob_nonspam (None bila tidak didukung)."""
        raw = self.pipeline.predict([text])[0]
        raw = raw.item() if hasattr(raw, "item") else raw
        label = self._label_of(raw)
        prob_spam = prob_nonspam = None
        if hasattr(self.pipeline, "predict_proba"):
            proba = self.pipeline.predict_proba([text])[0]
            for cls, value in zip(self.classes, proba):
                if cls == self.spam_class:
                    prob_spam = float(value)
                else:
                    prob_nonspam = float(value)
        return {"label": label, "prob_spam": prob_spam, "prob_nonspam": prob_nonspam}

    def explain(self, text, top=5):
        """Kata yang paling mendorong prediksi ke arah Spam atau Non-Spam.

        Untuk Multinomial Naive Bayes, log-odds = log prior + jumlah dari
        (nilai TF-IDF kata x selisih log-probabilitas kata pada kelas Spam vs Non-Spam).
        Fungsi ini menampilkan suku-suku penjumlahan tersebut apa adanya.
        """
        try:
            clf = self.pipeline[-1]
            flp = getattr(clf, "feature_log_prob_", None)
            if flp is None or len(flp) != 2:
                return {"spam": [], "non_spam": []}
            features = self.pipeline[:-1]
            matrix = features.transform([text])
            names = features[-1].get_feature_names_out()
            diff = flp[self.classes.index(self.spam_class)] - flp[self.classes.index(self.nonspam_class)]
            row = matrix.tocoo()
            terms = [(str(names[j]), float(v * diff[j])) for j, v in zip(row.col, row.data)]
            spam_terms = sorted((t for t in terms if t[1] > 0), key=lambda t: -t[1])[:top]
            ham_terms = sorted((t for t in terms if t[1] < 0), key=lambda t: t[1])[:top]
            fmt = lambda items: [{"term": t, "score": round(abs(s), 3)} for t, s in items]  # noqa: E731
            return {"spam": fmt(spam_terms), "non_spam": fmt(ham_terms)}
        except Exception:  # noqa: BLE001
            log.exception("Gagal membuat penjelasan kata")
            return {"spam": [], "non_spam": []}


model = SpamModel(MODEL_PATH)

# --------------------------------------------------------------------------
# Aplikasi Flask
# --------------------------------------------------------------------------
app = Flask(__name__, instance_path=str(BASE_DIR / "instance"))
_secret = os.environ.get("SECRET_KEY")
if not _secret:
    _secret = secrets.token_hex(32)
    log.warning("SECRET_KEY belum diatur lewat environment variable; memakai kunci acak sementara.")
app.config["SECRET_KEY"] = _secret
app.config["MAX_CONTENT_LENGTH"] = 64 * 1024  # tolak request berukuran besar
app.json.ensure_ascii = False

LABEL_TEXT = {"SPAM": "Spam", "NON_SPAM": "Non-Spam"}

NAV_ITEMS = [
    ("dashboard", "dashboard", "Dashboard"),
    ("detect", "scan", "Deteksi Komentar"),
    ("history", "history", "Riwayat"),
    ("model_info", "cpu", "Informasi Model"),
    ("about", "info", "Tentang"),
]


@app.context_processor
def inject_globals():
    return {
        "icon": icon_svg,
        "icon_paths": ICON_PATHS,
        "nav_items": NAV_ITEMS,
        "model_ready": model.ready,
        "model_error": model.error,
        "max_length": MAX_MESSAGE_LENGTH,
        "text_mode": TEXT_PREPROCESSING,
        "label_text": LABEL_TEXT,
    }


# --------------------------------------------------------------------------
# Database SQLite
# --------------------------------------------------------------------------
SCHEMA = """
CREATE TABLE IF NOT EXISTS analyses (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    message    TEXT NOT NULL,
    label      TEXT NOT NULL CHECK (label IN ('SPAM', 'NON_SPAM')),
    prob_spam  REAL,
    prob_nonspam   REAL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_analyses_created ON analyses (created_at);
CREATE INDEX IF NOT EXISTS idx_analyses_label ON analyses (label);
"""


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DATABASE_PATH) as conn:
        conn.executescript(SCHEMA)


init_db()


def utc_now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def row_to_dict(row):
    prob = None
    if row["label"] == "SPAM":
        prob = row["prob_spam"]
    elif row["label"] == "NON_SPAM":
        prob = row["prob_nonspam"]
    return {
        "id": row["id"],
        "message": row["message"],
        "label": row["label"],
        "prob_spam": row["prob_spam"],
        "prob_nonspam": row["prob_nonspam"],
        "probability": prob,
        "created_at": row["created_at"],
        "detail_url": "/history/%d" % row["id"],
    }


def fetch_analysis(analysis_id):
    row = get_db().execute("SELECT * FROM analyses WHERE id = ?", (analysis_id,)).fetchone()
    return row_to_dict(row) if row else None


# --------------------------------------------------------------------------
# Validasi & helper API
# --------------------------------------------------------------------------
def error_response(message, status):
    return jsonify({"ok": False, "error": message}), status


def validate_message(value):
    """Kembalikan (komentar_bersih, pesan_error)."""
    if not isinstance(value, str):
        return None, "Komentar harus berupa teks."
    text = value.replace("\x00", "").strip()
    if not text:
        return None, "Komentar tidak boleh kosong."
    if len(text) > MAX_MESSAGE_LENGTH:
        return None, "Komentar terlalu panjang (maksimal %d karakter)." % MAX_MESSAGE_LENGTH
    return text, None


def escape_like(term):
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def int_arg(name, default, minimum, maximum):
    try:
        value = int(request.args.get(name, default))
    except (TypeError, ValueError):
        value = default
    return max(minimum, min(maximum, value))


# --------------------------------------------------------------------------
# Halaman (HTML)
# --------------------------------------------------------------------------
@app.get("/")
def dashboard():
    return render_template("dashboard.html")


@app.get("/detect")
def detect():
    return render_template("detect.html")


@app.get("/history")
def history():
    return render_template("history.html")


@app.get("/history/<int:analysis_id>")
def detail(analysis_id):
    item = fetch_analysis(analysis_id)
    if item is None:
        return render_template(
            "error.html", code=404, title="Data tidak ditemukan",
            message="Riwayat analisis yang Anda cari tidak ada atau sudah dihapus.",
        ), 404
    explanation = (
        model.explain(clean_for_model(item["message"], TEXT_PREPROCESSING))
        if model.ready else {"spam": [], "non_spam": []}
    )
    return render_template(
        "detail.html", item=item, explanation_text=EXPLANATIONS[item["label"]],
        terms=explanation, info=model.info, signals=describe_signals(item["message"]),
    )


@app.get("/model")
def model_info():
    return render_template(
        "model_info.html", info=model.info, meta=MODEL_META, metrics=METRICS, text_mode=TEXT_PREPROCESSING,
        load_warnings=model.load_warnings,
    )


@app.get("/about")
def about():
    return render_template("about.html", dev=DEVELOPER)


# --------------------------------------------------------------------------
# API (JSON)
# --------------------------------------------------------------------------
@app.post("/api/predict")
def api_predict():
    if not request.is_json:
        return error_response("Permintaan harus berformat JSON.", 415)
    if not model.ready:
        return error_response(model.error or "Model belum tersedia.", 503)

    payload = request.get_json(silent=True) or {}
    text, problem = validate_message(payload.get("message") if isinstance(payload, dict) else None)
    if problem:
        return error_response(problem, 400)

    model_text = clean_for_model(text, TEXT_PREPROCESSING)
    if not model_text:
        return error_response("Komentar tidak berisi teks setelah dibersihkan (hanya @mention atau tanda RT).", 400)

    try:
        result = model.predict(model_text)
    except Exception:  # noqa: BLE001
        log.exception("Prediksi gagal")
        return error_response("Terjadi kesalahan saat memproses komentar. Silakan coba lagi.", 500)

    db = get_db()
    cursor = db.execute(
        "INSERT INTO analyses (message, label, prob_spam, prob_nonspam, created_at) VALUES (?, ?, ?, ?, ?)",
        (text, result["label"], result["prob_spam"], result["prob_nonspam"], utc_now_iso()),
    )
    db.commit()

    item = fetch_analysis(cursor.lastrowid)
    item["explanation"] = EXPLANATIONS[item["label"]]
    item["terms"] = model.explain(model_text)
    item["signals"] = describe_signals(text)
    item["has_proba"] = result["prob_spam"] is not None
    return jsonify({"ok": True, "result": item}), 201


@app.get("/api/stats")
def api_stats():
    db = get_db()
    totals = db.execute(
        "SELECT COUNT(*) AS total, COALESCE(SUM(label = 'SPAM'), 0) AS spam FROM analyses"
    ).fetchone()
    total, spam = totals["total"], totals["spam"]

    # Selisih zona waktu browser (menit) agar pengelompokan harian sesuai waktu lokal pengguna.
    offset = int_arg("tz_offset", 0, -840, 840)
    modifier = "%+d minutes" % offset
    local_today = (datetime.now(timezone.utc) + timedelta(minutes=offset)).date()
    days = [local_today - timedelta(days=i) for i in range(ACTIVITY_DAYS - 1, -1, -1)]
    cutoff = (datetime.now(timezone.utc) - timedelta(days=ACTIVITY_DAYS + 2)).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows = db.execute(
        "SELECT date(created_at, ?) AS d, label, COUNT(*) AS n FROM analyses "
        "WHERE created_at >= ? GROUP BY d, label",
        (modifier, cutoff),
    ).fetchall()
    counts = {(r["d"], r["label"]): r["n"] for r in rows}
    activity = [
        {
            "date": d.isoformat(),
            "spam": counts.get((d.isoformat(), "SPAM"), 0),
            "non_spam": counts.get((d.isoformat(), "NON_SPAM"), 0),
        }
        for d in days
    ]

    recent = db.execute("SELECT * FROM analyses ORDER BY created_at DESC, id DESC LIMIT 8").fetchall()
    return jsonify({
        "ok": True,
        "total": total,
        "spam": spam,
        "non_spam": total - spam,
        "spam_percent": round(spam * 100 / total, 1) if total else 0,
        "activity": activity,
        "recent": [row_to_dict(r) for r in recent],
    })


@app.get("/api/history")
def api_history():
    q = (request.args.get("q") or "").strip()[:200]
    label = (request.args.get("label") or "").upper()
    sort = request.args.get("sort", "newest")
    per_page = int_arg("per_page", DEFAULT_PAGE_SIZE, 1, 50)
    page = int_arg("page", 1, 1, 1_000_000)

    where, params = [], []
    if q:
        where.append("message LIKE ? ESCAPE '\\'")
        params.append("%" + escape_like(q) + "%")
    if label in ("SPAM", "NON_SPAM"):
        where.append("label = ?")
        params.append(label)
    clause = (" WHERE " + " AND ".join(where)) if where else ""
    order = "ASC" if sort == "oldest" else "DESC"

    db = get_db()
    total = db.execute("SELECT COUNT(*) FROM analyses" + clause, params).fetchone()[0]
    pages = max(1, -(-total // per_page))
    page = min(page, pages)
    rows = db.execute(
        "SELECT * FROM analyses%s ORDER BY created_at %s, id %s LIMIT ? OFFSET ?" % (clause, order, order),
        params + [per_page, (page - 1) * per_page],
    ).fetchall()
    return jsonify({
        "ok": True,
        "items": [row_to_dict(r) for r in rows],
        "total": total,
        "page": page,
        "pages": pages,
        "per_page": per_page,
    })


@app.delete("/api/history/<int:analysis_id>")
def api_delete_one(analysis_id):
    db = get_db()
    cursor = db.execute("DELETE FROM analyses WHERE id = ?", (analysis_id,))
    db.commit()
    if cursor.rowcount == 0:
        return error_response("Data tidak ditemukan.", 404)
    return jsonify({"ok": True})


@app.delete("/api/history")
def api_delete_all():
    db = get_db()
    cursor = db.execute("DELETE FROM analyses")
    db.commit()
    return jsonify({"ok": True, "deleted": cursor.rowcount})


# --------------------------------------------------------------------------
# Penanganan error (tanpa traceback untuk pengguna)
# --------------------------------------------------------------------------
def wants_json():
    return request.path.startswith("/api/")


@app.errorhandler(404)
def not_found(_e):
    if wants_json():
        return error_response("Endpoint tidak ditemukan.", 404)
    return render_template(
        "error.html", code=404, title="Halaman tidak ditemukan",
        message="Alamat yang Anda buka tidak tersedia.",
    ), 404


@app.errorhandler(405)
def method_not_allowed(_e):
    if wants_json():
        return error_response("Metode tidak diizinkan.", 405)
    return render_template(
        "error.html", code=405, title="Metode tidak diizinkan",
        message="Permintaan ini tidak dapat diproses.",
    ), 405


@app.errorhandler(413)
def too_large(_e):
    return error_response("Data yang dikirim terlalu besar.", 413)


@app.errorhandler(500)
def server_error(_e):
    log.exception("Kesalahan server")
    if wants_json():
        return error_response("Terjadi kesalahan pada server. Silakan coba lagi.", 500)
    return render_template(
        "error.html", code=500, title="Terjadi kesalahan",
        message="Maaf, terjadi kesalahan pada server. Silakan coba beberapa saat lagi.",
    ), 500


if __name__ == "__main__":
    app.run(
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "5000")),
        debug=os.environ.get("FLASK_DEBUG") == "1",
    )
