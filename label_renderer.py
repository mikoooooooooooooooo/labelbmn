from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
from typing import Optional

import requests
from PIL import Image, ImageDraw, ImageFont


@dataclass
class LabelConfig:
    # Ukuran mendekati contoh kamu (lebar ~ 864px, tinggi ~ 264px)
    width: int = 900
    height: int = 260

    # Area QR
    qr_size: int = 210
    qr_pad_right: int = 18
    qr_pad_top: int = 18

    # Area barcode
    barcode_height: int = 56
    barcode_pad_left: int = 18
    barcode_pad_bottom: int = 18

    # Padding umum
    pad_left: int = 18
    pad_top: int = 16


def _get_font(size: int) -> ImageFont.FreeTypeFont:
    """
    Coba pakai font bawaan (DejaVuSans). Kalau gagal, fallback default PIL.
    """
    try:
        return ImageFont.truetype("DejaVuSans.ttf", size=size)
    except Exception:
        return ImageFont.load_default()


def _fetch_image(url: str, timeout: int = 15) -> Optional[Image.Image]:
    if not url or not isinstance(url, str):
        return None
    try:
        r = requests.get(url, timeout=timeout)
        r.raise_for_status()
        img = Image.open(BytesIO(r.content)).convert("RGBA")
        return img
    except Exception:
        return None


def render_label(
    instansi_text: str,
    kode_satker_text: str,
    tahun: str,
    nama_barang: str,
    kb_nup: str,
    nup: str,
    barcode_url: str,
    qr_url: str,
    cfg: LabelConfig = LabelConfig(),
) -> Image.Image:
    # Canvas
    img = Image.new("RGB", (cfg.width, cfg.height), "white")
    draw = ImageDraw.Draw(img)

    # Fonts
    f_title = _get_font(34)
    f_mid = _get_font(24)
    f_big = _get_font(44)
    f_nup = _get_font(28)

    # --- QR ---
    qr = _fetch_image(qr_url)
    if qr is not None:
        qr = qr.resize((cfg.qr_size, cfg.qr_size), Image.LANCZOS)
        qr_x = cfg.width - cfg.qr_pad_right - cfg.qr_size
        qr_y = cfg.qr_pad_top
        img.paste(qr.convert("RGB"), (qr_x, qr_y))

        # NUP text di bawah QR (kanan)
        nup_text = f"NUP : {nup}"
        text_w = draw.textlength(nup_text, font=f_nup)
        draw.text(
            (qr_x + (cfg.qr_size - text_w) / 2, qr_y + cfg.qr_size + 8),
            nup_text,
            fill="black",
            font=f_nup,
        )

    # --- Header kiri ---
    x = cfg.pad_left
    y = cfg.pad_top

    draw.text((x, y), instansi_text, fill="black", font=f_title)
    y += 42
    draw.text((x, y), kode_satker_text, fill="black", font=f_mid)
    y += 30
    draw.text((x, y), str(tahun), fill="black", font=f_mid)

    # Nama barang
    y += 46
    draw.text((x, y), str(nama_barang), fill="black", font=f_mid)

    # KB.NUP besar
    y += 56
    draw.text((x, y), str(kb_nup), fill="black", font=f_big)

    # --- Barcode bawah kiri ---
    bc = _fetch_image(barcode_url)
    if bc is not None:
        # scale width biar muat area kiri (sampai sebelum QR)
        max_w = cfg.width - (cfg.qr_size + cfg.qr_pad_right + 40)
        target_h = cfg.barcode_height
        w, h = bc.size
        new_w = int(w * (target_h / h))
        bc = bc.resize((new_w, target_h), Image.LANCZOS)

        if new_w > max_w:
            # kalau terlalu lebar, shrink lagi
            bc = bc.resize((max_w, target_h), Image.LANCZOS)

        bc_x = cfg.barcode_pad_left
        bc_y = cfg.height - cfg.barcode_pad_bottom - target_h
        img.paste(bc.convert("RGB"), (bc_x, bc_y))

    return img
