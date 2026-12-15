# Twitter Spam Detection

Aplikasi web **Flask** untuk **identifikasi dan klasifikasi spam pada kolom komentar Twitter (X)**. Setiap komentar/balasan diklasifikasikan sebagai **Spam** atau **Non-Spam** oleh pipeline **TF-IDF + Multinomial Naive Bayes** (`spam_model.pkl`). Aplikasi tidak melatih ulang dan tidak mengubah model.

> **Penting: model yang terpasang belum dilatih pada komentar Twitter.**
> File `spam_model.pkl` yang dilampirkan identik byte-per-byte (MD5 `5afb5589…`) dengan model SMS pada proyek sebelumnya. Kosakatanya 8.090 kata dari pesan berbahasa Inggris, tanpa fitur khusus Twitter. Pada uji singkat, spam bergaya Twitter ada yang terlewat (misalnya ajakan *follow + giveaway + bit.ly* dinilai Non-Spam, dan spam berbahasa Indonesia ikut terlewat). Untuk akurasi optimal, latih ulang model memakai dataset komentar Twitter berlabel (lihat bagian *Melatih Ulang Model*).

## Fitur

- **Dashboard**: total komentar dianalisis, jumlah Spam/Non-Spam, persentase spam, grafik perbandingan, grafik aktivitas 14 hari, analisis terbaru (semua dari SQLite).
- **Deteksi Komentar**: penghitung karakter, validasi, contoh komentar Twitter, hasil Spam/Non-Spam, probabilitas (`predict_proba`), kata paling berpengaruh, dan **ciri komentar Twitter** (jumlah tautan, tautan pendek, @mention, #hashtag, RT, tanda seru, persentase huruf kapital).
- **Riwayat**: pencarian, filter Spam/Non-Spam, urutan tanggal, pagination, detail, hapus (dengan konfirmasi).
- **Detail Analisis**, **Informasi Model** (dibaca dari file model), **Tentang**.

## Struktur Project

```
twitter_spam_detection/
├── app.py               # backend Flask, pemuatan model, API, SQLite
├── preprocessing.py     # BARU: pembersihan teks Twitter + ciri komentar Twitter
├── spam_model.pkl       # model hasil pelatihan (jangan diubah)
├── requirements.txt
├── README.md
├── database.db          # dibuat otomatis saat pertama kali dijalankan
├── templates/           # base, dashboard, detect, history, detail, model_info, about, error
├── static/ (css/style.css, js/script.js, img/logo.svg)
└── instance/
```

## Menjalankan

Python 3.9 – 3.13.

```bash
cd twitter_spam_detection
python -m venv venv
# Windows: venv\Scripts\activate      macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
python app.py
```

Buka <http://127.0.0.1:5000>. Letakkan `spam_model.pkl` sejajar dengan `app.py` (atau atur `MODEL_PATH`). Disarankan mengatur `SECRET_KEY` (`export SECRET_KEY="teks-acak-panjang"`; Windows PowerShell: `$env:SECRET_KEY="..."`). Grafik dashboard memerlukan internet (Chart.js dari CDN).

## Konfigurasi

| Environment variable | Fungsi | Default |
|---|---|---|
| `SECRET_KEY` | Secret key Flask | acak setiap dijalankan |
| `MODEL_PATH` | Lokasi file model | `./spam_model.pkl` |
| `DATABASE_PATH` | Lokasi file SQLite | `./database.db` |
| `MAX_COMMENT_LENGTH` | Batas panjang komentar | `500` |
| `TEXT_PREPROCESSING` | `raw` atau `twitter` (lihat di bawah) | `raw` |
| `HOST` / `PORT` | Alamat/port server | `127.0.0.1` / `5000` |
| `FLASK_DEBUG` | `1` hanya untuk pengembangan | nonaktif |

Di bagian atas `app.py`: `DEVELOPER` (halaman Tentang), `MODEL_META` (nama dataset), dan `METRICS` (isi hanya dengan angka dari evaluasi notebook Anda; kosong = tidak ditampilkan).

## Pra-pemrosesan Teks: apa yang aman diubah?

Prinsipnya: **teks yang masuk ke model saat dipakai harus diproses persis seperti saat model dilatih.** Model sekarang memakai `TfidfVectorizer` bawaan (huruf kecil, token `\w\w+`, tanpa preprocessor), jadi dilatih pada teks mentah.

| Bagian | Status | Keterangan |
|---|---|---|
| Teks yang ditampilkan, riwayat, escape HTML, batas panjang | Aman diubah | Tidak memengaruhi fitur model. |
| Ciri komentar Twitter (`describe_signals`) | Aman | Hanya informasi tambahan, tidak masuk ke model. |
| `TEXT_PREPROCESSING=raw` (default) | Cocok dengan model sekarang | Teks apa adanya ke model. |
| `TEXT_PREPROCESSING=twitter` | **Hanya jika model dilatih dengan pembersihan yang sama** | Membuang `RT @user:`, @mention, mengubah `#tag` menjadi `tag`, dekode `&amp;`, merapikan spasi. URL sengaja dipertahankan karena sinyal spam. Dengan model SMS yang sekarang, mode ini mengubah distribusi input dan hasilnya tidak terjamin. |

## Melatih Ulang Model (disarankan)

Siapkan dataset komentar Twitter berlabel (kolom teks dan label 1 = Spam, 0 = Non-Spam). Di Google Colab, **pakai `preprocessing.py` yang sama** agar pelatihan dan aplikasi konsisten:

```python
import joblib, pandas as pd
from sklearn.pipeline import Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.naive_bayes import MultinomialNB
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report
from preprocessing import clean_for_model          # unggah preprocessing.py ke Colab

df = pd.read_csv("komentar_twitter.csv")            # kolom: text, label
df["clean"] = df["text"].astype(str).map(lambda t: clean_for_model(t, "twitter"))
X_tr, X_te, y_tr, y_te = train_test_split(df["clean"], df["label"], test_size=0.2,
                                          stratify=df["label"], random_state=42)
pipe = Pipeline([("tfidf", TfidfVectorizer(ngram_range=(1, 2), min_df=2)),
                 ("clf", MultinomialNB())])
pipe.fit(X_tr, y_tr)
print(classification_report(y_te, pipe.predict(X_te)))   # salin angkanya ke METRICS di app.py
joblib.dump(pipe, "spam_model.pkl")
```

Lalu ganti `spam_model.pkl`, jalankan dengan `TEXT_PREPROCESSING=twitter`, dan isi `MODEL_META` serta `METRICS`. Aplikasi menerima kelas bernama `0/1` maupun `spam/non-spam`. Samakan versi scikit-learn di `requirements.txt` dengan versi di Colab (`sklearn.__version__`).

## Mengatasi Error Umum

| Masalah | Solusi |
|---|---|
| `ModuleNotFoundError` | Aktifkan venv lalu `pip install -r requirements.txt`. |
| Banner merah "File model tidak ditemukan" | Letakkan `spam_model.pkl` di folder yang sama dengan `app.py`. |
| Banner merah "Model gagal dimuat" | `pip install scikit-learn==1.6.1` (atau versi yang dipakai saat melatih). |
| `InconsistentVersionWarning` | Versi scikit-learn berbeda dari versi pelatihan; samakan. |
| Port 5000 dipakai | `PORT=5001 python app.py` (PowerShell: `$env:PORT=5001; python app.py`). |
| Grafik kosong | Chart.js dimuat dari CDN; butuh internet. |
| Database dari proyek SMS lama error | Skema berubah (label `NON_SPAM`). Hapus `database.db` lama atau gunakan `DATABASE_PATH` baru. |

## Keamanan

Query SQLite berparameter; teks pengguna di-escape (Jinja2) dan ditulis dengan `textContent`; panjang dibatasi; API wajib JSON; traceback tidak ditampilkan. Aplikasi tidak memiliki login, jadi riwayat dibagi untuk semua pengunjung; tambahkan autentikasi sebelum dipublikasikan. Untuk produksi gunakan `gunicorn -w 2 -b 0.0.0.0:8000 app:app`.
