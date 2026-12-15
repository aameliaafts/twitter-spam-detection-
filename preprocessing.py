"""Pra-pemrosesan teks khusus komentar/balasan Twitter (X).

Dua hal yang sengaja DIPISAHKAN di sini:

1. ``clean_for_model``: teks yang benar-benar dimasukkan ke model.
   Harus SAMA dengan pembersihan yang dipakai saat model dilatih. Karena
   spam_model.pkl yang ada dilatih pada teks mentah (TfidfVectorizer bawaan,
   tanpa preprocessor), mode bawaan adalah "raw" (teks tidak diubah).
   Mode "twitter" disediakan untuk model yang kelak dilatih ulang pada dataset
   komentar Twitter dengan fungsi pembersihan yang sama persis.

2. ``describe_signals``: ciri khas Twitter (tautan, @mention, #hashtag, RT, dst.)
   yang hanya DITAMPILKAN sebagai informasi tambahan. Tidak memengaruhi prediksi.
"""
import html
import re

URL_RE = re.compile(r"(?:https?://|www\.)[^\s]+", re.IGNORECASE)
SHORTENER_RE = re.compile(
    r"\b(?:bit\.ly|t\.co|tinyurl\.com|goo\.gl|ow\.ly|is\.gd|buff\.ly|cutt\.ly|rebrand\.ly|shorturl\.at|s\.id)/\S+",
    re.IGNORECASE,
)
MENTION_RE = re.compile(r"(?<![\w@])@(\w{1,15})")
HASHTAG_RE = re.compile(r"(?<![\w#&])#(\w+)")
RETWEET_RE = re.compile(r"^\s*RT\s+@\w+:?\s*", re.IGNORECASE)
SPACES_RE = re.compile(r"\s+")

MODES = ("raw", "twitter")


def clean_for_model(text, mode="raw"):
    """Kembalikan teks yang akan diberikan ke model.

    raw     : tidak diubah (sesuai model yang ada sekarang).
    twitter : buang awalan "RT @user:", hapus @mention, ubah "#tag" menjadi "tag",
              dekode entitas HTML (&amp;), rapikan spasi. URL sengaja dipertahankan
              karena tautan adalah sinyal spam yang penting.
    """
    if mode != "twitter":
        return text
    text = html.unescape(text)
    text = RETWEET_RE.sub("", text)
    text = MENTION_RE.sub(" ", text)
    text = HASHTAG_RE.sub(r"\1", text)
    return SPACES_RE.sub(" ", text).strip()


def describe_signals(text):
    """Ciri komentar Twitter yang ditemukan di teks (heuristik, bukan keluaran model).

    Mengembalikan list dict: label, value (teks), flag (True bila patut diwaspadai).
    """
    urls = URL_RE.findall(text)
    shortlinks = SHORTENER_RE.findall(text)
    mentions = MENTION_RE.findall(text)
    hashtags = HASHTAG_RE.findall(text)
    is_rt = bool(RETWEET_RE.match(text))
    exclaims = text.count("!")
    letters = [c for c in text if c.isalpha()]
    upper_ratio = (sum(c.isupper() for c in letters) / len(letters)) if letters else 0.0

    # tautan pendek yang tidak diawali http:// juga dihitung sebagai tautan
    link_count = len(urls) + len([s for s in shortlinks if not any(s in u for u in urls)])

    return [
        {"label": "Tautan", "value": str(link_count), "flag": link_count > 0},
        {"label": "Tautan pendek", "value": str(len(shortlinks)), "flag": len(shortlinks) > 0},
        {"label": "@mention", "value": str(len(mentions)), "flag": len(mentions) >= 3},
        {"label": "#hashtag", "value": str(len(hashtags)), "flag": len(hashtags) >= 4},
        {"label": "Retweet (RT)", "value": "Ya" if is_rt else "Tidak", "flag": False},
        {"label": "Tanda seru", "value": str(exclaims), "flag": exclaims >= 3},
        {"label": "Huruf kapital", "value": "%d%%" % round(upper_ratio * 100),
         "flag": len(letters) >= 10 and upper_ratio > 0.6},
    ]
