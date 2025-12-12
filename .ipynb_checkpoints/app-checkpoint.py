from __future__ import annotations

import os
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED

import pandas as pd
import streamlit as st
from reportlab.lib.pagesizes import landscape
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader

from label_renderer import render_label


APP_TITLE = "Cetak Label BMN (MKRI)"
CSV_PATH_DEFAULT = os.path.join("data", "BMN Aktif.csv")


def load_csv(path: str) -> pd.DataFrame:
    # Penting: KB.NUP & NUP harus string biar tidak jadi scientific notation.
    df = pd.read_csv(path, dtype={"KB.NUP": "string", "NUP": "string", "TP": "string"})
    # rapikan
    if "Unnamed: 8" in df.columns:
        df = df.drop(columns=["Unnamed: 8"])
    # pastikan kolom wajib ada
    needed = ["TP", "NB", "KB.NUP", "NUP", "BC", "QR"]
    missing = [c for c in needed if c not in df.columns]
    if missing:
        raise ValueError(f"Kolom CSV kurang: {missing}")
    # isi NaN -> ""
    df = df.fillna("")
    return df


def img_to_png_bytes(img) -> bytes:
    bio = BytesIO()
    img.save(bio, format="PNG")
    return bio.getvalue()


def build_pdf_one_label_per_page(label_png_list: list[bytes], label_px_w: int, label_px_h: int) -> bytes:
    """
    1 label per halaman.
    Ukuran halaman PDF diset mengikuti rasio label.
    """
    # 1 point = 1/72 inch. Kita “map” pixel -> point secara sederhana.
    # Kamu bisa tweak scale kalau ukuran print terasa kebesaran/kekecilan.
    scale = 0.8
    page_w = label_px_w * scale
    page_h = label_px_h * scale

    bio = BytesIO()
    c = canvas.Canvas(bio, pagesize=(page_w, page_h))

    for png in label_png_list:
        img_reader = ImageReader(BytesIO(png))
        c.drawImage(img_reader, 0, 0, width=page_w, height=page_h, preserveAspectRatio=True, anchor='c')
        c.showPage()

    c.save()
    return bio.getvalue()


st.set_page_config(page_title=APP_TITLE, layout="wide")
st.title(APP_TITLE)

with st.sidebar:
    st.subheader("Sumber Data")
    uploaded = st.file_uploader("Upload CSV BMN (opsional)", type=["csv"])
    csv_path = CSV_PATH_DEFAULT

    instansi_text = st.text_input("Text instansi", "Mahkamah Konstitusi RI")
    kode_satker_text = st.text_input("Text kode satker", "077010199653910000KP")

    st.divider()
    export_mode = st.radio("Mode Export", ["PDF (1 label per halaman)", "ZIP PNG"], index=0)

# Load data
try:
    if uploaded is not None:
        df = pd.read_csv(uploaded, dtype={"KB.NUP": "string", "NUP": "string", "TP": "string"}).fillna("")
        if "Unnamed: 8" in df.columns:
            df = df.drop(columns=["Unnamed: 8"])
    else:
        df = load_csv(csv_path)
except Exception as e:
    st.error(f"Gagal baca CSV: {e}")
    st.stop()

st.caption(f"Total baris data: {len(df)}")

# Tabel + pilihan baris
st.subheader("Pilih BMN yang mau dicetak")

# Buat kolom display yang enak
df_view = df.copy()
df_view["TP"] = df_view["TP"].astype(str)
df_view["NUP"] = df_view["NUP"].astype(str)
df_view["KB.NUP"] = df_view["KB.NUP"].astype(str)

# Multiselect pakai index
options = df_view.index.tolist()
default_sel = options[:1] if len(options) else []

selected_idx = st.multiselect(
    "Pilih baris (berdasarkan index CSV)",
    options=options,
    default=default_sel,
)

st.dataframe(
    df_view[["TP", "NB", "KB.NUP", "NUP"]].loc[selected_idx] if selected_idx else df_view[["TP", "NB", "KB.NUP", "NUP"]].head(20),
    use_container_width=True,
)

colA, colB = st.columns([1, 1])

if selected_idx:
    row0 = df_view.loc[selected_idx[0]]
    tahun = str(row0["TP"])
    nama_barang = str(row0["NB"])
    kb_nup = str(row0["KB.NUP"])
    nup = str(row0["NUP"])
    bc_url = str(row0["BC"])
    qr_url = str(row0["QR"])

    # Preview 1 label
    with colA:
        st.subheader("Preview (1 label)")
        label_img = render_label(
            instansi_text=instansi_text,
            kode_satker_text=kode_satker_text,
            tahun=tahun,
            nama_barang=nama_barang,
            kb_nup=kb_nup,
            nup=nup,
            barcode_url=bc_url,
            qr_url=qr_url,
        )
        st.image(label_img, use_container_width=True)

    # Generate semua label terpilih
    with colB:
        st.subheader("Export")
        st.write(f"Jumlah label dipilih: **{len(selected_idx)}**")

        if st.button("Generate & Download", type="primary"):
            png_list = []
            for i in selected_idx:
                r = df_view.loc[i]
                img = render_label(
                    instansi_text=instansi_text,
                    kode_satker_text=kode_satker_text,
                    tahun=str(r["TP"]),
                    nama_barang=str(r["NB"]),
                    kb_nup=str(r["KB.NUP"]),
                    nup=str(r["NUP"]),
                    barcode_url=str(r["BC"]),
                    qr_url=str(r["QR"]),
                )
                png_list.append(img_to_png_bytes(img))

            if export_mode.startswith("PDF"):
                # ambil ukuran label dari hasil render pertama
                w, h = label_img.size
                pdf_bytes = build_pdf_one_label_per_page(png_list, w, h)
                st.download_button(
                    "Download PDF",
                    data=pdf_bytes,
                    file_name="label_bmn.pdf",
                    mime="application/pdf",
                )
            else:
                bio = BytesIO()
                with ZipFile(bio, "w", ZIP_DEFLATED) as z:
                    for idx, png in zip(selected_idx, png_list):
                        r = df_view.loc[idx]
                        fname = f"label_{r['KB.NUP']}_NUP{r['NUP']}.png".replace("/", "_")
                        z.writestr(fname, png)

                st.download_button(
                    "Download ZIP PNG",
                    data=bio.getvalue(),
                    file_name="label_bmn_png.zip",
                    mime="application/zip",
                )
else:
    st.info("Pilih minimal 1 baris untuk preview/export.")
