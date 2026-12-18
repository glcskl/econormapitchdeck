#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Сборка автономной веб-презентации ЭкоНорма BY в один HTML-файл.

Всё (шрифт, логотип, фото команды, QR-код) встраивается в HTML как data URI:
презентация открывается офлайн и не делает ни одного внешнего запроса.
"""

import base64
import io
import json
import math
import os
import re

from PIL import Image, ImageDraw, ImageOps
import qrcode

BASE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(BASE, "fonts")
IMAGES = os.path.join(BASE, "assets")
QR_DIR = os.path.join(BASE, "qr")
OUT = os.path.join(BASE, "index.html")

SITE_URL = "https://glcskl.github.io/eko-norma/index.html"


def b64(path, mime):
    with open(path, "rb") as fh:
        return "url(data:" + mime + ";base64," + base64.b64encode(fh.read()).decode() + ")"


# Прямоугольники лиц в исходниках (x1, y1, x2, y2), найдены один раз через Vision.
# Используются, чтобы оба портрета в карточках были одного масштаба и по центру.
FACE_BOXES = {
    "tokar.png": (361.8, 371.1, 529.5, 538.8),
    "hristich.png": (275.1, 353.6, 614.9, 693.4),
}


def portrait(path, width=640, height=800, quality=90):
    """Портрет 4:5: лицо одного размера, без растяжения и без серой подложки."""
    im = ImageOps.exif_transpose(Image.open(path)).convert("RGBA")
    face = FACE_BOXES.get(os.path.basename(path))
    if face:
        fw, fh = face[2] - face[0], face[3] - face[1]
        scale = (width * 0.42) / max(fw, fh)  # лицо ~42% ширины кадра
        cw, ch = width / scale, height / scale
        cx, cy = (face[0] + face[2]) / 2, (face[1] + face[3]) / 2
        left = max(0, min(cx - width / (2 * scale), im.width - cw))
        top = max(0, min(cy - (height * 0.34) / scale, im.height - ch))
        im = im.crop((int(left), int(top), int(left + cw), int(top + ch)))
    else:
        alpha_box = im.getchannel("A").point(lambda v: 255 if v > 12 else 0).getbbox()
        if alpha_box:
            pad = 18
            im = im.crop(
                (
                    max(0, alpha_box[0] - pad),
                    max(0, alpha_box[1] - pad),
                    min(im.width, alpha_box[2] + pad),
                    min(im.height, alpha_box[3] + pad),
                )
            )
    fit = min(width / im.width, height / im.height)
    im = im.resize((max(1, int(im.width * fit)), max(1, int(im.height * fit))), Image.LANCZOS)
    canvas = Image.new("RGBA", (width, height), (249, 251, 247, 255))
    canvas.alpha_composite(im, ((width - im.width) // 2, (height - im.height) // 2))
    buf = io.BytesIO()
    canvas.convert("RGB").save(buf, "JPEG", quality=quality, optimize=True)
    return "url(data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode() + ")"


def make_qr(url, filename, px=560):
    """Фирменный QR в стиле сайта: зелёные точки и квадратные локаторы."""
    os.makedirs(QR_DIR, exist_ok=True)
    q = qrcode.QRCode(box_size=1, border=2, error_correction=qrcode.constants.ERROR_CORRECT_M)
    q.add_data(url)
    q.make(fit=True)
    m = q.modules
    n = len(m)
    s = max(1, px // (n + 4))
    border = 2 * s  # тихая зона: 2 модуля по краям
    img = Image.new("RGB", ((n + 4) * s, (n + 4) * s), "white")
    draw = ImageDraw.Draw(img)
    locator = 7
    for i in range(n):
        for j in range(n):
            if not m[i][j]:
                continue
            x0, y0 = border + j * s, border + i * s
            corner = (
                (i < locator and j < locator)
                or (i < locator and j >= n - locator)
                or (i >= n - locator and j < locator)
            )
            if corner:
                draw.rectangle((x0, y0, x0 + s - 1, y0 + s - 1), fill=(23, 69, 47))
            else:
                r = s * 0.38
                cx, cy = x0 + s / 2, y0 + s / 2
                draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(23, 69, 47))
    img.save(os.path.join(QR_DIR, filename), optimize=True)
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True)
    return "url(data:image/png;base64," + base64.b64encode(buf.getvalue()).decode() + ")"


def build_map_svg():
    """Статическая версия карты плотности с сайта: контур РБ + гексагоны по городам."""
    with open(os.path.join(IMAGES, "belarus.geo.json"), encoding="utf-8") as fh:
        geo = json.load(fh)
    polygon = geo["features"][0]["geometry"]["coordinates"][0]
    with open(os.path.join(IMAGES, "map-data.js"), encoding="utf-8") as fh:
        data = fh.read()
    cities = []
    for name, lat, lon, target, pilot, risk in re.findall(
        r"name:'([^']+)'[^}]*lat:([\d.]+),\s*lon:([\d.]+),[^}]*target:(\d+),\s*pilot:(true|false),\s*risk:'(\w+)'",
        data,
    ):
        cities.append(
            {
                "name": name,
                "x": 26 + (float(lon) - 23.0) / 9.9 * 588,
                "y": 372 - (float(lat) - 51.1) / 5.2 * 348,
                "target": int(target),
                "pilot": pilot == "true",
                "risk": risk,
            }
        )

    def hex_points(cx, cy, r):
        return " ".join(
            f"{cx + r * math.cos(math.radians(60 * k - 30)):.1f},"
            f"{cy + r * math.sin(math.radians(60 * k - 30)):.1f}"
            for k in range(6)
        )

    def fmt(n):
        return f"{n:,}".replace(",", " ")

    palette = {
        "high": "#6fb98a",
        "medium": "#4c9a70",
        "low": "#3f7b5c",
        "amber": "#c99f57",
    }
    out = [
        '<svg class="geo-map" viewBox="0 0 640 400" role="img" '
        'aria-label="Карта плотности целевых организаций по Беларуси">',
        '<defs><pattern id="grid" width="32" height="32" patternUnits="userSpaceOnUse">'
        '<path d="M32 0H0V32" fill="none" stroke="rgba(255,255,255,.045)" stroke-width="1"/>'
        "</pattern></defs>",
        '<rect width="640" height="400" fill="url(#grid)"/>',
    ]
    outline = " ".join(
        f"{26 + (lon - 23.0) / 9.9 * 588:.1f},{372 - (lat - 51.1) / 5.2 * 348:.1f}"
        for lon, lat in polygon
    )
    out.append(f'<polygon points="{outline}" fill="#103428" stroke="#3c7a5b" stroke-width="1.5"/>')

    for c in cities:
        density = 7.0 + min(2.5, c["target"] / 3600)
        radius = 12 + math.sqrt(c["target"]) / 7
        rings = 3 if c["target"] > 1000 else 2
        color = "#e5b35c" if c["pilot"] else palette.get(c["risk"], "#4c9a70")
        opacity = min(0.82, 0.3 + c["target"] / 14000)
        for q in range(-rings, rings + 1):
            for s in range(-rings, rings + 1):
                if abs(q + s) > rings:
                    continue
                hx = c["x"] + q * density * 1.75
                hy = c["y"] + (s + q / 2) * density * 1.5
                if math.hypot(hx - c["x"], hy - c["y"]) > radius:
                    continue
                pts = hex_points(hx, hy, density * 0.82)
                out.append(
                    f'<polygon points="{hex_points(hx, hy + 2.5, density * 0.82)}" '
                    f'fill="#061b14" opacity=".35"/>'
                )
                out.append(
                    f'<polygon points="{pts}" fill="{color}" opacity="{opacity:.2f}" '
                    'stroke="rgba(255,255,255,.12)" stroke-width=".6"/>'
                )

    majors = {"Минск", "Витебск", "Гомель", "Брест", "Гродно", "Могилёв"}
    for c in cities:
        x, y = c["x"], c["y"]
        if c["pilot"]:
            out.append(
                f'<circle cx="{x:.1f}" cy="{y:.1f}" r="13" fill="none" stroke="#e5b35c" '
                'stroke-width="1.5" opacity=".65"/>'
            )
            out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="#f4c877"/>')
            out.append(
                f'<text x="{x - 68:.1f}" y="{y - 20:.1f}" fill="#f7dfb4" '
                'font-size="14" font-weight="800">ВИТЕБСК · ПИЛОТ</text>'
            )
            out.append(
                f'<text x="{x - 68:.1f}" y="{y + 27:.1f}" fill="#e8f3ec" '
                f'font-size="12" font-weight="700">{fmt(c["target"])} организаций</text>'
            )
        else:
            out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3" fill="#d8f0e1"/>')
            if c["name"] in majors:
                lx = x + 10 if c["name"] != "brest" else x + 10
                out.append(
                    f'<text x="{lx:.1f}" y="{y - 6:.1f}" fill="#e8f3ec" '
                    f'font-size="11.5" font-weight="700">{c["name"]}</text>'
                )
                out.append(
                    f'<text x="{lx:.1f}" y="{y + 9:.1f}" fill="#9ccfb0" '
                    f'font-size="10">{fmt(c["target"])}</text>'
                )
    out.append(
        '<g transform="translate(24,26)">'
        '<circle cx="0" cy="0" r="5" fill="#e5b35c"/>'
        '<text x="12" y="4" fill="#cfe4d6" font-size="10">пилотный регион</text>'
        '<circle cx="140" cy="0" r="5" fill="#6fb98a"/>'
        '<text x="152" y="4" fill="#cfe4d6" font-size="10">плотность целевых организаций</text>'
        "</g>"
    )
    out.append("</svg>")
    return "\n".join(out)


MAP = build_map_svg()

FONT = b64(os.path.join(FONTS, "Manrope.ttf"), "font/ttf")
LOGO = b64(os.path.join(IMAGES, "logo.svg"), "image/svg+xml")
PH1 = portrait(os.path.join(IMAGES, "tokar.png"))
PH2 = portrait(os.path.join(IMAGES, "hristich.png"))
QR = make_qr(SITE_URL, "eko-norma.png")

VARS = (
    "--font-manrope:" + FONT + ";\n"
    "--logo:" + LOGO + ";\n"
    "--ph1:" + PH1 + ";\n"
    "--ph2:" + PH2 + ";\n"
    "--qrsite:" + QR + ";\n"
)

HTML = r"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="theme-color" content="#17452f">
<meta name="description" content="ЭкоНорма BY — учёт отходов, который выдерживает проверку. Питч-дек в одном HTML-файле.">
<title>ЭкоНорма BY — питч-дек</title>
<style>
@font-face{font-family:'Manrope';src:var(--font-manrope) format('truetype');font-style:normal;font-weight:200 800;font-display:swap}
:root{
__VARS__
  --forest:#17452f;--forest-deep:#103525;--green:#2f8f5b;--green-dark:#226c45;
  --leaf:#7fb069;--mint:#e9f3e7;--mint-2:#f2f8ef;--sage:#b8cfb4;
  --cream:#f9fbf7;--paper:#fff;--ink:#1b3327;--muted:#61776a;--line:#dce8da;
  --red:#b8665a;--amber:#b98a3d;--blue:#5b86a8;
  --side:clamp(22px,6vw,88px);--pad:clamp(18px,3.5vh,38px);
}
*,*::before,*::after{box-sizing:border-box}
html,body{height:100%;margin:0}
body{font-family:'Manrope',system-ui,-apple-system,sans-serif;background:var(--cream);color:var(--ink);
  overflow:hidden;-webkit-font-smoothing:antialiased;text-rendering:optimizeLegibility}
img,svg{display:block;max-width:100%}

/* ---------- каркас слайдов ---------- */
.slide{position:fixed;inset:0;display:none;overflow:hidden;z-index:1;
  background:radial-gradient(90% 80% at 88% 6%,#f2f8ef 0%,var(--cream) 58%);}
.slide.active{display:block}
.slide.enter{display:block;animation:slideIn .68s cubic-bezier(.22,.8,.36,1) both}
.slide.leave{display:block;animation:slideOut .32s ease both}
.slide.dark{background:linear-gradient(155deg,#0d2a22 0%,#133a2e 100%);color:#e8f3ec}
@keyframes slideIn{from{opacity:0;transform:translateX(4vw) scale(.985)}to{opacity:1;transform:none}}
@keyframes slideOut{from{opacity:1;transform:none}to{opacity:0;transform:translateX(-3vw) scale(.99)}}
.inner{position:relative;z-index:2;height:100%;padding:var(--pad) var(--side);
  display:flex;flex-direction:column;justify-content:center;overflow-y:auto;scrollbar-width:thin}
.rv{animation:rise .75s cubic-bezier(.22,.8,.36,1) both;animation-delay:var(--d,0s)}
@keyframes rise{from{opacity:0;transform:translateY(18px)}to{opacity:1;transform:none}}

/* ---------- типографика ---------- */
.kicker,.eyebrow{display:inline-flex;align-items:center;gap:9px;text-transform:uppercase;
  letter-spacing:.15em;font-size:.66rem;font-weight:800;color:var(--green-dark);
  padding:6px 12px;border:1px solid #cfe2ca;border-radius:100px;background:rgba(255,255,255,.65)}
.kicker i{width:6px;height:6px;border-radius:50%;background:var(--leaf)}
.dark .kicker{color:#a9d8b8;border-color:rgba(169,216,184,.28);background:rgba(255,255,255,.05)}
h1,h2,h3,h4,p{margin:0}
h1,h2,h3{line-height:1.12;letter-spacing:-.045em;font-weight:800}
h1{font-size:clamp(2.1rem,4.4vw,3.65rem);color:var(--forest-deep);margin:16px 0 14px}
.dark h1,.dark h2{color:#f4fbf7}
h2{font-size:clamp(1.65rem,3vw,2.5rem);color:var(--forest-deep);margin:12px 0 10px}
h2 small{display:block;font-size:.44em;letter-spacing:-.02em;font-weight:600;color:var(--green-dark);margin-top:8px}
.dark h2 small{color:var(--leaf)}
h1 em,h2 em{font-style:normal;color:var(--green)}
.dark h1 em,.dark h2 em{color:var(--leaf)}
.lead{color:var(--muted);font-size:clamp(.88rem,1.15vw,1.02rem);line-height:1.6;max-width:760px}
.dark .lead{color:rgba(232,243,236,.78)}
.note{font-size:.71rem;color:var(--muted);line-height:1.5}
.dark .note{color:rgba(232,243,236,.55)}
.head{margin-bottom:clamp(16px,2.6vh,30px)}

/* ---------- сетки и карточки ---------- */
.grid{display:grid;gap:clamp(10px,1.4vw,18px)}
.g3{grid-template-columns:repeat(3,minmax(0,1fr))}
.g2{grid-template-columns:repeat(2,minmax(0,1fr))}
.g4{grid-template-columns:repeat(4,minmax(0,1fr))}
.card{background:var(--paper);border:1px solid var(--line);border-radius:16px;
  padding:clamp(13px,1.8vw,22px);box-shadow:0 10px 26px rgba(23,69,47,.035)}
.card .ico{width:34px;height:34px;border-radius:10px;display:grid;place-items:center;
  background:var(--mint);color:var(--green-dark);font-size:1rem;font-weight:800;margin-bottom:12px}
.card.red .ico{background:#f8eeeb;color:var(--red)}
.card.amber .ico{background:#f8f1e5;color:var(--amber)}
.card.blue .ico{background:#edf2f7;color:var(--blue)}
.card h3{font-size:clamp(.92rem,1.25vw,1.08rem);color:var(--forest);margin-bottom:6px}
.card p{font-size:clamp(.74rem,.95vw,.85rem);color:var(--muted);line-height:1.5}
.card .tag{display:inline-block;margin-top:10px;font-size:.64rem;font-weight:800;
  color:var(--green-dark);background:var(--mint-2);border:1px solid var(--line);
  padding:4px 10px;border-radius:100px}
.card.red .tag{color:var(--red);background:#fbf4f2;border-color:#f0dedb}
.dark .card{background:rgba(255,255,255,.055);border-color:rgba(255,255,255,.13);box-shadow:none}
.dark .card h3{color:#f4fbf7}
.dark .card p{color:rgba(232,243,236,.76)}
.dark .card .ico{background:rgba(127,176,105,.18);color:var(--leaf)}
.dark .card .tag{background:rgba(127,176,105,.12);border-color:rgba(127,176,105,.28);color:var(--leaf)}
.hero-split{display:grid;grid-template-columns:1.05fr .95fr;gap:clamp(20px,4vw,64px);align-items:center}

/* ---------- цифры ---------- */
.stats{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:clamp(8px,1.2vw,16px)}
.stat{background:var(--paper);border:1px solid var(--line);border-radius:16px;padding:clamp(12px,1.7vw,22px)}
.stat strong{display:block;font-size:clamp(1.5rem,3vw,2.5rem);font-weight:800;
  letter-spacing:-.055em;line-height:1;color:var(--forest)}
.stat span{display:block;margin-top:7px;font-size:clamp(.63rem,.85vw,.76rem);color:var(--muted);line-height:1.4}
.stat.accent strong{color:var(--green)}
.stat.warn strong{color:var(--amber)}
.dark .stat{background:rgba(255,255,255,.06);border-color:rgba(255,255,255,.13)}
.dark .stat strong{color:#f4fbf7}
.dark .stat span{color:rgba(232,243,236,.68)}
.money{display:flex;align-items:baseline;gap:8px;flex-wrap:wrap}
.money b{font-size:clamp(1.7rem,3vw,2.6rem);font-weight:800;letter-spacing:-.05em;color:var(--forest)}
.money span{font-size:.75rem;color:var(--muted)}
.bignum{font-size:clamp(1.9rem,3.4vw,3rem);font-weight:800;letter-spacing:-.06em;line-height:.95;
  color:var(--forest);font-variant-numeric:tabular-nums;margin-top:12px}
.bignum small{font-size:.34em;letter-spacing:-.01em;color:var(--muted);font-weight:700;margin-left:6px}
.bignum::after{content:'';display:block;width:38px;height:3px;border-radius:2px;background:var(--green);margin-top:12px}

/* ---------- декорации ---------- */
.leaf-deco{position:absolute;z-index:0;width:min(38vw,520px);color:var(--sage);opacity:.3;
  right:-6vw;top:-8vh;transform:rotate(12deg);pointer-events:none}
.leaf-deco.bottom{right:auto;left:-10vw;top:auto;bottom:-18vh;transform:rotate(-24deg);opacity:.2}
.dark .leaf-deco{color:#9dd1ae;opacity:.12}
.brand-line{display:flex;align-items:center;gap:9px;font-weight:800;color:var(--forest);letter-spacing:-.04em}
.brand-line .mark{width:34px;height:34px;flex:0 0 34px;border-radius:10px;background-image:var(--logo);background-size:contain}
.dark .brand-line{color:#f4fbf7}
.author-line{display:flex;flex-wrap:wrap;align-items:center;gap:8px;font-size:.74rem;color:var(--muted);margin-top:18px}
.author-line b{color:var(--forest);font-weight:800}
.author-line .sep{color:var(--sage)}
.dark .author-line{color:rgba(232,243,236,.65)}
.dark .author-line b{color:var(--leaf)}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin-top:18px}
.chip{font-size:.68rem;font-weight:700;color:var(--green-dark);background:rgba(255,255,255,.7);
  border:1px solid #cfe2ca;border-radius:100px;padding:7px 13px}
.dark .chip{background:rgba(255,255,255,.06);border-color:rgba(255,255,255,.16);color:#d8ecdf}

/* ---------- мокап кабинета ---------- */
.mock-window{background:var(--paper);border:1px solid var(--line);border-radius:18px;overflow:hidden;
  box-shadow:0 20px 50px rgba(23,69,47,.08);width:100%;max-width:520px;margin-inline:auto}
.mock-topbar{display:flex;align-items:center;gap:10px;padding:10px 16px;background:var(--mint-2);
  border-bottom:1px solid var(--line);font-size:.66rem;color:var(--muted)}
.mock-dots{display:flex;gap:5px}
.mock-dots i{width:7px;height:7px;border-radius:50%;background:var(--sage)}
.mock-lock{margin-left:auto;color:var(--green);font-weight:800}
.mock-body{padding:clamp(14px,2vw,24px)}
.mock-heading{display:flex;align-items:flex-start;justify-content:space-between;gap:10px}
.mock-heading small{display:block;color:var(--muted);font-size:.64rem}
.mock-heading strong{display:block;font-size:.98rem;margin-top:2px;color:var(--forest)}
.mock-badge{background:var(--mint);color:var(--green-dark);font-size:.62rem;font-weight:800;
  padding:6px 10px;border-radius:100px;white-space:nowrap}
.gauge-row{display:flex;align-items:center;gap:18px;margin-top:18px}
.gauge{position:relative;flex:0 0 92px;height:92px;border-radius:50%;display:grid;place-items:center;
  background:conic-gradient(var(--green) 92%,var(--mint) 0)}
.gauge-inner{width:72px;height:72px;border-radius:50%;background:#fff;display:grid;place-content:center;text-align:center}
.gauge-inner strong{font-size:1.5rem;line-height:1;letter-spacing:-.05em;color:var(--forest)}
.gauge-inner small{font-size:.55rem;color:var(--muted)}
.mock-list{flex:1;display:grid;gap:7px;margin:0;font-size:.68rem;color:var(--ink)}
.mock-list li{display:flex;align-items:center;gap:8px;opacity:0;animation:rowIn .5s forwards}
.mock-list li:nth-child(1){animation-delay:.5s}.mock-list li:nth-child(2){animation-delay:.62s}
.mock-list li:nth-child(3){animation-delay:.74s}.mock-list li:nth-child(4){animation-delay:.86s}
@keyframes rowIn{from{opacity:0;transform:translateX(8px)}to{opacity:1;transform:none}}
.mock-ok,.mock-warn{width:16px;height:16px;flex:0 0 16px;border-radius:50%;display:grid;place-items:center;
  font-size:.6rem;font-weight:800;background:var(--mint);color:var(--green-dark)}
.mock-warn{background:#f8f0e2;color:var(--amber)}
.mock-foot{display:flex;align-items:center;gap:7px;margin-top:16px;padding-top:13px;
  border-top:1px solid var(--line);font-size:.66rem;color:var(--muted)}
.mock-foot b{color:var(--green-dark)}

/* ---------- таблица конкурентов ---------- */
.tbl{display:grid;gap:8px}
.trow{display:grid;grid-template-columns:52px minmax(0,1.05fr) minmax(0,1.25fr) minmax(0,1.15fr);
  gap:clamp(10px,1.6vw,22px);align-items:center;padding:clamp(10px,1.5vh,16px) clamp(12px,1.6vw,22px);
  background:var(--paper);border:1px solid var(--line);border-radius:14px}
.trow.head-row{background:transparent;border:0;padding:0 22px -4px;font-size:.64rem;font-weight:800;
  text-transform:uppercase;letter-spacing:.14em;color:var(--muted)}
.trow .num{font-size:1.15rem;font-weight:800;color:var(--sage);letter-spacing:-.04em}
.trow b{display:block;color:var(--forest);font-size:clamp(.85rem,1.1vw,1rem);letter-spacing:-.02em}
.trow p{font-size:clamp(.68rem,.88vw,.8rem);color:var(--muted);line-height:1.45}
.trow .ours{color:var(--green-dark);font-weight:700}
.trow.win{background:var(--mint);border-color:var(--sage)}
.trow.win .num,.trow.win b{color:var(--forest)}

/* ---------- команда ---------- */
.team{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:clamp(12px,2vw,24px);
  max-width:760px;margin-inline:auto;width:100%}
.member{display:flex;flex-direction:column;align-items:center;text-align:center;
  background:var(--paper);border:1px solid var(--line);border-radius:20px;
  padding:clamp(14px,2vw,24px)}
.member .photo{width:min(100%,215px);aspect-ratio:4/5;border-radius:14px;margin-bottom:14px;
  background-color:var(--cream);background-size:cover;background-position:center;
  border:1px solid var(--line)}
.member .ph1{background-image:var(--ph1)}
.member .ph2{background-image:var(--ph2)}
.member h3{font-size:clamp(.95rem,1.4vw,1.2rem);color:var(--forest-deep)}
.member .role{font-size:.72rem;font-weight:800;color:var(--green-dark);margin:6px 0 8px}
.member p{font-size:clamp(.68rem,.9vw,.8rem);color:var(--muted);line-height:1.5}
.member .focus{margin-top:8px;font-size:.66rem;font-weight:700;color:var(--forest)}

/* ---------- qr ---------- */
.qr-wrap{display:flex;align-items:center;gap:clamp(18px,3vw,44px);flex-wrap:wrap}
.qrbox{flex:0 0 auto;width:clamp(150px,20vh,220px);height:clamp(150px,20vh,220px);
  background-color:#fff;background-image:var(--qrsite);background-size:cover;background-position:center;
  border-radius:20px;box-shadow:0 12px 34px rgba(0,0,0,.12)}
.qr-final{display:flex;flex-direction:column;align-items:center;text-align:center;gap:20px}
.qr-final .qrbox{width:clamp(180px,30vh,280px);height:clamp(180px,30vh,280px)}
.linkline{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-top:12px}
.linkline a,.linkline span{font-size:clamp(.72rem,1vw,.86rem);font-weight:700;color:var(--green-dark)}
.dark .linkline a{color:var(--leaf)}
.linkline .box{border:1px solid var(--line);border-radius:100px;padding:7px 14px;background:rgba(255,255,255,.7)}
.dark .linkline .box{border-color:rgba(255,255,255,.18);background:rgba(255,255,255,.06)}

/* ---------- карта и контакты ---------- */
.map-panel{position:relative;border-radius:18px;overflow:hidden;min-height:0;
  border:1px solid rgba(255,255,255,.14);background:linear-gradient(155deg,#0b241c,#123a2e);
  box-shadow:0 16px 40px rgba(11,36,28,.18)}
.geo-map{width:100%;height:100%;display:block}
.map-panel::after{content:'Оценочная визуализация по данным Белстат и модели проекта';
  position:absolute;left:16px;bottom:10px;font-size:.58rem;color:rgba(232,243,236,.55)}
.contact-grid{display:grid;grid-template-columns:1.55fr .8fr;gap:clamp(12px,2vw,24px);
  align-items:stretch;min-height:0;flex:1}
.contact-side{display:flex;flex-direction:column;justify-content:space-between;gap:10px;min-width:0}
.figures{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px}
.figure{background:var(--paper);border:1px solid var(--line);border-radius:14px;padding:clamp(8px,1.2vw,14px)}
.figure b{display:block;font-size:clamp(1rem,1.8vw,1.55rem);font-weight:800;letter-spacing:-.055em;
  line-height:1;color:var(--forest);font-variant-numeric:tabular-nums}
.figure span{display:block;margin-top:6px;font-size:.57rem;color:var(--muted);line-height:1.35}
.figure.hl{background:var(--mint);border-color:var(--sage)}
.qr-mini{display:flex;align-items:center;gap:clamp(10px,1.6vw,18px);background:var(--paper);
  border:1px solid var(--line);border-radius:16px;padding:clamp(8px,1.2vw,14px);min-width:0}
.qr-mini .qrbox{width:clamp(76px,11vh,122px);height:clamp(76px,11vh,122px);border-radius:12px}
.qr-mini small{display:block;font-size:.58rem;letter-spacing:.12em;text-transform:uppercase;
  font-weight:800;color:var(--green-dark)}
.qr-mini b{display:block;font-size:clamp(.7rem,1vw,.86rem);color:var(--forest);margin-top:5px;
  overflow-wrap:anywhere;line-height:1.35}
.contact-list{display:grid;gap:8px}
.contact-list a,.contact-list span{display:flex;align-items:center;justify-content:space-between;gap:10px;
  padding:9px 13px;border:1px solid var(--line);border-radius:12px;background:var(--paper);
  font-size:clamp(.66rem,.9vw,.78rem);color:var(--ink);text-decoration:none}
.contact-list b{font-weight:800;color:var(--forest)}
.contact-list em{font-style:normal;font-size:.58rem;letter-spacing:.12em;text-transform:uppercase;
  color:var(--muted);font-weight:800}
.dark .contact-list a,.dark .contact-list span{background:rgba(255,255,255,.06);border-color:rgba(255,255,255,.14)}

/* ---------- навигация ---------- */
.topbar{position:fixed;z-index:60;top:14px;left:var(--side);right:var(--side);display:flex;
  align-items:center;justify-content:space-between;pointer-events:none}
.topbar .brand-line{font-size:.86rem;background:rgba(249,251,247,.9);border:1px solid var(--line);
  border-radius:100px;padding:5px 12px 5px 6px;backdrop-filter:blur(10px)}
.topbar .brand-line .mark{width:24px;height:24px;flex-basis:24px;border-radius:7px}
.counter{font-size:.68rem;font-weight:800;letter-spacing:.16em;color:var(--forest);
  background:rgba(249,251,247,.9);border:1px solid var(--line);border-radius:100px;
  padding:8px 14px;backdrop-filter:blur(10px)}
.pdf-btn{pointer-events:auto;font-size:.68rem;font-weight:800;letter-spacing:.1em;text-decoration:none;
  color:#fff;background:var(--forest);border-radius:100px;padding:8px 15px;transition:.2s}
.pdf-btn:hover{background:var(--green-dark);transform:translateY(-1px)}
.topbar-right{display:flex;align-items:center;gap:8px;pointer-events:none}
.dots{position:fixed;bottom:20px;left:50%;transform:translateX(-50%);display:flex;gap:7px;z-index:60;align-items:center}
.dots span{width:7px;height:7px;border-radius:99px;background:#b9cdbd;cursor:pointer;transition:all .3s}
.dots span.on{width:26px;background:var(--green)}
.nav{position:fixed;bottom:14px;right:clamp(14px,3vw,32px);z-index:60;display:flex;gap:8px}
.nav button{width:40px;height:40px;border-radius:12px;background:rgba(255,255,255,.86);
  border:1px solid var(--line);color:var(--forest);font-size:18px;cursor:pointer;
  backdrop-filter:blur(8px);transition:.2s}
.nav button:hover{border-color:var(--green);background:#fff;transform:translateY(-1px)}
.hint{position:fixed;bottom:24px;left:var(--side);z-index:60;font-size:.64rem;color:var(--muted);
  letter-spacing:.06em;opacity:.8}
.dark~.hint{color:rgba(232,243,236,.6)}

@media print{
  @page{size:A4 landscape;margin:0}
  html,body{height:auto;background:#fff;overflow:visible}
  body{-webkit-print-color-adjust:exact;print-color-adjust:exact}
  .slide,.slide.active,.slide.enter,.slide.leave{position:relative!important;inset:auto!important;
    display:block!important;width:297mm;height:210mm;overflow:hidden;
    page-break-after:always;break-after:page;animation:none!important;transform:none!important;opacity:1!important}
  .slide:last-of-type{page-break-after:auto;break-after:auto}
  .inner{height:210mm!important;padding:16mm 18mm!important;overflow:visible!important;
    justify-content:flex-start!important}
  .topbar,.dots,.nav,.hint,.leaf-deco{display:none!important}
  .hero-split,.card,.qr-wrap{display:block!important}
  .mock-window{display:block!important;width:100%!important;max-width:none!important;margin:4mm 0 0!important;
    border:1px solid var(--line)!important;border-radius:3mm!important;box-shadow:none!important;overflow:hidden!important}
  .mock-topbar{display:block!important;padding:1.5mm 2mm!important;font-size:7pt!important}
  .mock-dots{display:none!important}
  .mock-lock{display:inline!important;margin-left:4mm!important;font-size:7pt!important}
  .mock-body{padding:2mm!important}
  .mock-heading{display:block!important}
  .mock-heading small{font-size:7pt!important}
  .mock-heading strong{font-size:9pt!important}
  .mock-badge{font-size:7pt!important;padding:1mm 2mm!important}
  .gauge-row{display:flex!important;align-items:center!important;gap:3mm!important;margin-top:2mm!important}
  .gauge{width:18mm!important;height:18mm!important;flex:0 0 18mm!important;border-width:1.5mm!important}
  .gauge-inner{width:14mm!important;height:14mm!important}
  .gauge-inner strong{font-size:12pt!important}
  .gauge-inner small{font-size:6pt!important}
  .mock-list{display:block!important;font-size:7pt!important}
  .mock-list li{display:block!important;opacity:1!important;animation:none!important;
    padding:1mm 0!important;border-bottom:1px solid var(--line)!important}
  .mock-ok,.mock-warn{display:inline-block!important;width:3mm!important;height:3mm!important;margin-right:1mm!important}
  .rv{animation:none!important;opacity:1!important;transform:none!important}
  .mock-list li{opacity:1!important;animation:none!important}
  .card,.stat,.member,.figure,.trow{box-shadow:none!important;break-inside:avoid}
  h1{font-size:38pt!important}h2{font-size:27pt!important}
  .lead{font-size:11pt!important;max-width:none}
  .team{max-width:190mm}
  .member .photo{width:55mm}
  .qrbox{width:46mm!important;height:46mm!important}
  img.mark,img.photo,img.qrbox{object-fit:cover;display:block}
  /* Печать: никаких flex-column со space-between — они накладывают блоки друг на друга */
  .contact-grid{display:grid!important;grid-template-columns:1.45fr .85fr!important;
    gap:6mm!important;align-items:start!important;flex:none!important;min-height:0!important}
  .contact-side{display:block!important;flex:none!important;min-height:0!important}
  .figures{margin-bottom:5mm!important}
  .qr-mini{display:grid!important;grid-template-columns:auto minmax(0,1fr)!important;
    gap:4mm!important;align-items:center!important;margin:5mm 0!important}
  .qr-mini .qrbox{width:38mm!important;height:38mm!important}
  .contact-list{margin-top:5mm!important}
  .qr-final{display:block!important;text-align:center!important}
  .qr-final .qrbox{margin:0 auto 6mm!important}
  .qr-final .linkline{margin-top:6mm!important}
  .card,.stat,.member,.figure,.trow,.hero-split,.team,.grid,.stats,.map-panel{break-inside:avoid}
}
@media(max-width:980px){
  .g3,.g4{grid-template-columns:repeat(2,minmax(0,1fr))}
  .hero-split{grid-template-columns:1fr;gap:16px}
  .hero-split .mock-window{max-width:440px}
  .leaf-deco{width:60vw;opacity:.18}
  .contact-grid{grid-template-columns:1fr;gap:10px}
  .map-panel{min-height:min(42vh,320px)}
  .contact-side{gap:8px}
  .hint{display:none}
}
@media(max-width:720px){
  :root{--pad:16px;--side:18px}
  h1{font-size:1.95rem}h2{font-size:1.5rem}
  .lead{font-size:.84rem}
  .g2,.g3,.g4,.stats,.team{grid-template-columns:1fr}
  .stats{grid-template-columns:repeat(2,minmax(0,1fr))}
  .trow{grid-template-columns:34px 1fr;gap:6px 10px}
  .trow>div:nth-child(3),.trow>div:nth-child(4){grid-column:2}
  .trow.head-row{display:none}
  .member .photo{width:min(100%,180px)}
  .mock-window{display:none}
  .dots{bottom:12px}.nav{bottom:8px;right:10px}
  .nav button{width:34px;height:34px}
}
@media(max-width:420px){.stats{grid-template-columns:1fr}.stat{padding:10px 14px}}
@media(prefers-reduced-motion:reduce){.rv,.mock-list li,.slide.active,.slide.enter,.slide.leave{animation:none}}
</style>
</head>
<body>

<div class="topbar">
  <div class="brand-line"><span class="mark" aria-hidden="true"></span>ЭкоНорма<span style="color:var(--green)">BY</span></div>
  <div class="topbar-right"><a class="pdf-btn" href="presentation.pdf" download>↓ PDF</a><div class="counter" id="counter">01 / 11</div></div>
</div>

<!-- 01 · НАЗВАНИЕ ПРОЕКТА -->
<section class="slide active">
  <svg class="leaf-deco" viewBox="0 0 100 100" fill="none" stroke="currentColor" stroke-width="1.4" aria-hidden="true"><path d="M88 10C44 10 16 34 16 66c0 13 10 24 24 24 32 0 52-28 52-66 0-6-2-10-4-14z"/><path d="M8 92c8-28 26-46 56-58"/><path d="M30 76c8-14 18-24 32-32M46 88c4-16 12-28 24-38"/></svg>
  <div class="inner">
    <div class="hero-split">
      <div>
        <div class="brand-line rv" style="--d:.06s"><span class="mark" aria-hidden="true"></span>ЭкоНорма<span style="color:var(--green)">BY</span></div>
        <span class="kicker rv" style="--d:.1s"><i></i> Учебный проект · ЛЭС · Экология · B2B SaaS</span>
        <h1 class="rv" style="--d:.14s">Учёт отходов,<br><em>который выдерживает проверку</em></h1>
        <p class="lead rv" style="--d:.2s">Заменяем папки с журналами ПОД-9 и ПОД-10 на один понятный сервис. Ведём учёт за вас, следим за законодательством и говорим «готов к проверке» ещё до визита инспектора.</p>
        <div class="chips rv" style="--d:.26s"><span class="chip">Web-кабинет + Telegram-бот</span><span class="chip">Индекс готовности</span><span class="chip">Оплата в BYN</span></div>
        <div class="author-line rv" style="--d:.32s"><span>Авторы:</span><b>Токарь Глеб Максимович</b><span class="sep">·</span><b>Христич Даниил Андреевич</b></div>
      </div>
      <div class="rv" style="--d:.24s">
        <div class="mock-window">
          <div class="mock-topbar"><span class="mock-dots"><i></i><i></i><i></i></span> ekonorma.by / кабинет <span class="mock-lock">● защищено</span></div>
          <div class="mock-body">
            <div class="mock-heading"><div><small>ООО «Витебск-Продукт»</small><strong>Индекс готовности</strong></div><span class="mock-badge">✓ Готов к проверке</span></div>
            <div class="gauge-row">
              <div class="gauge"><div class="gauge-inner"><strong>92<span>%</span></strong><small>готовность</small></div></div>
              <ul class="mock-list">
                <li><span class="mock-ok">✓</span> Журнал ПОД-9 — обновлён сегодня</li>
                <li><span class="mock-ok">✓</span> Паспорт отхода — актуален</li>
                <li><span class="mock-ok">✓</span> Договор с перевозчиком — до 31.12</li>
                <li><span class="mock-warn">!</span> Акт списания — обновить</li>
              </ul>
            </div>
            <div class="mock-foot">✦ <b>Telegram-бот:</b> напоминание закрыть акт списания до 25 числа</div>
          </div>
        </div>
      </div>
    </div>
  </div>
</section>

<!-- 02 · ПРОБЛЕМА -->
<section class="slide">
  <div class="inner">
    <div class="head rv"><span class="kicker"><i></i> 02 / Проблема</span>
      <h2>Экология — это не только про природу.<br><em>Это про штрафы и бумажную волокиту</em></h2>
      <p class="lead">Малый бизнес обязан вести учёт отходов, но делает это так, словно живёт в 2005 году.</p></div>
    <div class="grid g3 rv" style="--d:.14s">
      <div class="card red"><div class="ico">01</div><h3>Жёсткий контроль</h3><p>Ст. 16.44 КоАП РБ: до 30 БВ для должностных лиц, до 100 БВ для ИП и до 500 БВ для юрлиц — до 22 500 BYN. За грубые нарушения — приостановка работы.</p><span class="tag">Главный страх: нет журнала в момент проверки</span></div>
      <div class="card amber"><div class="ico">02</div><h3>Бумажный учёт</h3><p>ПОД-9 и ПОД-10, паспорта, договоры и акты живут в папках и разрозненных Excel. Данные дублируются, версии расходятся, историю не восстановить.</p><span class="tag">Проверка = ночь на переписывание</span></div>
      <div class="card blue"><div class="ico">03</div><h3>Текучесть ответственных</h3><p>Штатного эколога в малой организации нет: обязанности висят на бухгалтере или завхозе. После увольнения знания теряются, новичок разбирается неделями.</p><span class="tag">Онбординг за 1 день вместо недель</span></div>
    </div>
    <div class="stats rv" style="--d:.22s;margin-top:clamp(12px,2vh,22px)">
      <div class="stat"><strong>135 000</strong><span>организаций МСБ в РБ</span></div>
      <div class="stat warn"><strong>50 000+</strong><span>нарушений выявляют ежегодно</span></div>
      <div class="stat warn"><strong>500 БВ</strong><span>максимальный штраф юрлицу</span></div>
      <div class="stat accent"><strong>240 BYN</strong><span>в год — стоимость подписки</span></div>
    </div>
  </div>
</section>

<!-- 03 · РЕШЕНИЕ / ПОЗИЦИОНИРОВАНИЕ -->
<section class="slide dark">
  <svg class="leaf-deco" viewBox="0 0 100 100" fill="none" stroke="currentColor" stroke-width="1.4" aria-hidden="true"><path d="M88 10C44 10 16 34 16 66c0 13 10 24 24 24 32 0 52-28 52-66 0-6-2-10-4-14z"/><path d="M8 92c8-28 26-46 56-58"/><path d="M30 76c8-14 18-24 32-32M46 88c4-16 12-28 24-38"/></svg>
  <div class="inner">
    <div class="head rv"><span class="kicker"><i></i> 03 / Решение · позиционирование</span>
      <h2>ЭкоНорма BY — <em>комплаенс, который делает работу за вас</em></h2>
      <p class="lead">Веб-приложение, созданное под законодательство Беларуси: от классификатора отходов до протокола готовности. От регистрации до готовности — один день.</p></div>
    <div class="grid g3 rv" style="--d:.12s">
      <div class="card"><div class="ico">01</div><h3>Журналы ПОД-9 и ПОД-10</h3><p>Электронный учёт с историей изменений. Никаких переписанных папок и утерянных листов.</p></div>
      <div class="card"><div class="ico">02</div><h3>Паспорта и акты</h3><p>Классификатор отходов, готовые паспорта, автоматическая генерация актов и договоров.</p></div>
      <div class="card"><div class="ico">03</div><h3>Индекс готовности</h3><p>Одна цифра на главном экране: что в порядке, что нужно доделать до визита инспектора.</p></div>
      <div class="card"><div class="ico">04</div><h3>Telegram-бот</h3><p>Напоминания ответственному сотруднику и быстрая проверка знаний без отрыва от работы.</p></div>
      <div class="card"><div class="ico">05</div><h3>Отчёты собственнику</h3><p>Протоколы, динамика потоков, доля переработки и все документы для проверки — в одном месте.</p></div>
      <div class="card"><div class="ico">06</div><h3>Оплата в BYN</h3><p>Подписка в белорусских рублях с закрывающими документами и договором с местным разработчиком.</p></div>
    </div>
  </div>
</section>

<!-- 04 · ЦА -->
<section class="slide">
  <div class="inner">
    <div class="head rv"><span class="kicker"><i></i> 04 / Целевая аудитория</span>
      <h2>Портрет потребителя: <em>малый бизнес, у которого есть отходы и инспектор</em></h2>
      <p class="lead">Владелец или главный бухгалтер организации на 1–10 площадок. Штатного эколога нет, а требования законодательства и штраф за нарушение — реальные.</p></div>
    <div class="grid g2 rv" style="--d:.12s">
      <div class="card" style="display:flex;gap:18px;align-items:flex-start"><div class="ico" style="flex:0 0 34px">01</div><div><h3>Кто принимает решение</h3><p>Владелец МСБ, главный бухгалтер или ответственный за экологию. Боится штрафа по ст. 16.44 КоАП и хочет видеть готовность к проверке за 30 секунд.</p><span class="tag">Без ИТ-отдела · запуск за 1 день · 240 BYN/год</span></div></div>
      <div class="card"><div class="ico">02</div><h3>Ключевые сегменты</h3><p>Производство и мастерские · общепит и кофе-пойнты · торговля и склады · автосервисы и СТО. У всех — учётные отходы, договор с перевозчиком и сезонные проверки.</p><span class="tag">Пилот — Витебск, затем областные центры</span></div>
    </div>
    <div class="stats rv" style="--d:.2s;margin-top:clamp(12px,2vh,22px)">
      <div class="stat"><strong>53 120</strong><span>целевых организаций (SAM-база)</span></div>
      <div class="stat"><strong>204 400</strong><span>ИП в РБ — расширение базы</span></div>
      <div class="stat accent"><strong>1 440</strong><span>целевых организаций в Витебске — пилот</span></div>
      <div class="stat"><strong>1–10</strong><span>площадок у типичного клиента</span></div>
    </div>
  </div>
</section>

<!-- 05 · КОНКУРЕНТЫ -->
<section class="slide">
  <div class="inner">
    <div class="head rv"><span class="kicker"><i></i> 05 / Конкуренты</span>
      <h2>Как решают сегодня — <em>и почему этого мало</em></h2>
      <p class="lead">Рынок учёта отходов в Беларуси фрагментирован: клиенты выбирают между рутиной, дорогими системами и разовыми консультациями.</p></div>
    <div class="tbl rv" style="--d:.12s">
      <div class="trow head-row"><div></div><div>Подход</div><div>Почему не идеально</div><div>Ответ ЭкоНорма BY</div></div>
      <div class="trow"><div class="num">01</div><div><b>Бумажные журналы и Excel</b></div><div><p>Заполняются вручную, часто уже после проверки. Нет локализации под РБ, ПОД-9/10 и классификатор подгоняются вручную.</p></div><div><p class="ours">Электронные журналы с историей, классификатор и № 31 — из коробки.</p></div></div>
      <div class="trow"><div class="num">02</div><div><b>Российские экологические ERP</b></div><div><p>Мощные, но дорогие, с валютными платежами и сложным внедрением. Юрлицам непросто получать закрывающие документы.</p></div><div><p class="ours">Оплата в BYN, закрывающие документы, договор с местным разработчиком.</p></div></div>
      <div class="trow"><div class="num">03</div><div><b>Внешние консультанты</b></div><div><p>Разовая помощь, не решающая ежедневный учёт. ERP за тысячи долларов неподъёмна для мастерской.</p></div><div><p class="ours">Подписка от 240 BYN/год и ежедневная работа в кабинете + боте.</p></div></div>
      <div class="trow win"><div class="num">✓</div><div><b>ЭкоНорма BY</b></div><div><p>Сфокусирована на малом бизнесе Беларуси и регуляторном спросе: ПОД-9/10, индекс готовности, проверка за 30 секунд.</p></div><div><p class="ours">Локальная, доступная, быстрая: запуск за 1 день без ИТ-отдела.</p></div></div>
    </div>
  </div>
</section>

<!-- 06 · УТП -->
<section class="slide">
  <div class="inner">
    <div class="head rv"><span class="kicker"><i></i> 06 / УТП</span>
      <h2>Конкурентное преимущество: <em>готовность к проверке как сервис</em></h2>
      <p class="lead">Не ещё один журнал, а понятный цифровой процесс с измеримым результатом — одной цифрой индекса готовности.</p></div>
    <div class="grid g2 rv" style="--d:.12s">
      <div class="card"><div class="ico">01</div><h3>Локализация под РБ из коробки</h3><p>ПОД-9/10, классификатор отходов, Постановление № 31 и требования Минприроды учтены в продукте.</p></div>
      <div class="card"><div class="ico">02</div><h3>Индекс готовности за 30 секунд</h3><p>Без регистрации: демонстрационный чек-лист показывает риск и список первоочередных шагов.</p></div>
      <div class="card"><div class="ico">03</div><h3>Старт за один день</h3><p>Регистрация, инвентаризация и первый учёт без ИТ-отдела и долгих внедрений.</p></div>
      <div class="card"><div class="ico">04</div><h3>Своя валюта и документы</h3><p>Подписка в белорусских рублях, закрывающие документы для налоговой, обновление базы при изменении законодательства.</p></div>
    </div>
    <div class="grid g3 rv" style="--d:.2s;margin-top:clamp(12px,2vh,22px)">
      <div class="stat"><strong>240 BYN</strong><span>годовый чек для микро-бизнеса</span></div>
      <div class="stat accent"><strong>12×</strong><span>LTV / CAC за 3 года</span></div>
      <div class="stat"><strong>~3 мес.</strong><span>окупаемость привлечения клиента</span></div>
    </div>
  </div>
</section>

<!-- 07 · РЫНОК -->
<section class="slide">
  <div class="inner">
    <div class="head rv"><span class="kicker"><i></i> 07 / Рынок</span>
      <h2>Ёмкость рынка: <em>TAM → SAM → SOM</em></h2>
      <p class="lead">Оценка по модели B2B SaaS. Средний чек — 240 BYN в год для одного заведения.</p></div>
    <div class="grid g3 rv" style="--d:.12s">
      <div class="card"><div class="ico">TAM</div><h3>Общий рынок</h3><div class="bignum">32,4<small>млн BYN / год</small></div><p style="margin-top:10px">135 000 организаций МСБ × 240 BYN. С учётом ИП верхняя граница — свыше 81 млн BYN.</p></div>
      <div class="card"><div class="ico">SAM</div><h3>Доступный рынок</h3><div class="bignum">12,75<small>млн BYN / год</small></div><p style="margin-top:10px">53 120 малых организаций, образующих учётные отходы. Крупные игроки и госсектор исключены.</p></div>
      <div class="card" style="background:var(--mint);border-color:var(--sage)"><div class="ico">SOM</div><h3>Цель на 3 года</h3><div class="bignum">383<small>тыс. BYN / год</small></div><p style="margin-top:10px">Консервативные 3% от SAM: около 1 594 клиента × 240 BYN (~118 тыс. USD).</p></div>
    </div>
    <div class="card rv" style="--d:.2s;margin-top:clamp(12px,2vh,22px);display:flex;gap:clamp(14px,3vw,42px);flex-wrap:wrap;align-items:center;justify-content:space-between">
      <div><h3>Региональный пилот · Витебск</h3><p>54 493 субъекта МСП в области, 9 005 юрлиц. Допущение: 40% юрлиц в областном центре и 40% из них образуют учётные отходы.</p></div>
      <div class="stats" style="flex:1 1 480px"><div class="stat"><strong>1 440</strong><span>целевых организаций</span></div><div class="stat"><strong>346 тыс.</strong><span>BYN SAM города в год</span></div><div class="stat"><strong>~10 тыс.</strong><span>BYN SOM при 3% за 3 года</span></div></div>
    </div>
  </div>
</section>

<!-- 08 · ЭКОНОМИКА -->
<section class="slide">
  <div class="inner">
    <div class="head rv"><span class="kicker"><i></i> 08 / Экономика</span>
      <h2>Сколько нужно ресурсов — <em>денег и времени</em></h2>
      <p class="lead">Небольшой чек, обязательный спрос и масштабируемая подписка. Раунд рассчитан на запуск MVP и пилот в Витебске с выходом в 2 региона.</p></div>
    <div class="grid g2 rv" style="--d:.12s">
      <div class="card"><div class="ico">01</div><h3>Деньги: раунд 45 000 BYN</h3><p>~13 500 USD, pre-seed на 6–9 месяцев. Разработка — 45% (20 250 BYN), маркетинг — 25% (11 250), методология и юридическая база — 15% (6 750), операционные — 15% (6 750).</p><span class="tag">Цель: MVP + пилот, 120+ платящих клиентов</span></div>
      <div class="card"><div class="ico">02</div><h3>Время: от идеи до Scale</h3><p>Месяцы 1–3 — MVP и 10–15 пилотов в Витебске. 4–6 — V1.0, автоакты и экспорт в 1С, 80+ клиентов. 7–12+ — ИИ-ассистент, маркетплейс, выход в другие регионы, 300+ клиентов.</p><span class="tag">Первая ценность клиента — за 1 день</span></div>
    </div>
    <div class="stats rv" style="--d:.2s;margin-top:clamp(12px,2vh,22px)">
      <div class="stat"><strong>240 / 540</strong><span>BYN в год: «Микро» / «Бизнес»</span></div>
      <div class="stat"><strong>60 BYN</strong><span>CAC — стоимость привлечения</span></div>
      <div class="stat accent"><strong>12×</strong><span>LTV / CAC, окупаемость ~3 мес.</span></div>
      <div class="stat warn"><strong>18–20 мес.</strong><span>до операционной безубыточности</span></div>
    </div>
    <p class="note rv" style="--d:.26s;margin-top:10px">* Показатели — плановая модель проекта для обсуждения с партнёрами и инвесторами, не публичная оферта.</p>
  </div>
</section>

<!-- 09 · КОМАНДА -->
<section class="slide">
  <div class="inner">
    <div class="head rv"><span class="kicker"><i></i> 09 / Команда</span>
      <h2>Кто делает продукт: <em>роли, сфера и опыт относительно проекта</em></h2>
      <p class="lead">Два основателя — продуктовое управление и маркетинг. Каждый отвечает за свой участок, а не за «всё понемногу».</p></div>
    <div class="team rv" style="--d:.12s">
      <article class="member">
        <div class="photo ph1" role="img" aria-label="Токарь Глеб Максимович"></div>
        <h3>Токарь Глеб Максимович</h3>
        <div class="role">CEO · продукт и партнёрства</div>
        <p>Разработка и управление цифровыми продуктами: workdo.ru, StartUp Space VSTU, хакатоны.</p>
        <p class="focus">В проекте: стратегия, бизнес-модель, логика ПОД-9/10.</p>
      </article>
      <article class="member">
        <div class="photo ph2" role="img" aria-label="Христич Даниил Андреевич"></div>
        <h3>Христич Даниил Андреевич</h3>
        <div class="role">Маркетолог · CustDev</div>
        <p>Маркетинг и исследование аудитории в учебных и хакатон-проектах Space University.</p>
        <p class="focus">В проекте: позиционирование, каналы, коммуникация с МСБ.</p>
      </article>
    </div>
    <div class="chips rv" style="--d:.2s;margin-top:clamp(12px,2vh,22px)">
      <span class="chip">Учебный проект ЛЭС · 2026</span>
      <span class="chip">Пилот: Витебск → область</span>
      <span class="chip">ПОД-9/10 · Постановление № 31</span>
    </div>
  </div>
</section>

<!-- 10 · ГЕОГРАФИЯ И КОНТАКТЫ -->
<section class="slide">
  <div class="inner">
    <div class="head rv"><span class="kicker"><i></i> 10 / География и контакты</span>
      <h2>Витебск — пилот, <em>дальше — область</em></h2>
      <p class="lead">Плотность целевых организаций по городам Беларуси из модели проекта.</p></div>
    <div class="contact-grid rv" style="--d:.12s">
      <div class="map-panel">__MAP__</div>
      <div class="contact-side">
        <div class="figures">
          <div class="figure"><b>53 120</b><span>целевых организаций в РБ</span></div>
          <div class="figure hl"><b>1 440</b><span>в Витебске — пилот</span></div>
          <div class="figure"><b>240 BYN</b><span>средний чек в год</span></div>
        </div>
        <div class="qr-mini">
          <div class="qrbox"></div>
          <div><small>Сайт проекта</small><b>glcskl.github.io/eko-norma</b></div>
        </div>
        <div class="contact-list">
          <a href="https://t.me/glebentired" target="_blank" rel="noopener"><em>Telegram</em><b>@glebentired</b></a>
          <a href="https://github.com/glcskl/eko-norma" target="_blank" rel="noopener"><em>Код</em><b>github.com/glcskl/eko-norma</b></a>
        </div>
      </div>
    </div>
  </div>
</section>

<!-- 11 · ФИНАЛЬНЫЙ СЛАЙД -->
<section class="slide dark">
  <svg class="leaf-deco bottom" viewBox="0 0 100 100" fill="none" stroke="currentColor" stroke-width="1.4" aria-hidden="true"><path d="M88 10C44 10 16 34 16 66c0 13 10 24 24 24 32 0 52-28 52-66 0-6-2-10-4-14z"/><path d="M8 92c8-28 26-46 56-58"/><path d="M30 76c8-14 18-24 32-32M46 88c4-16 12-28 24-38"/></svg>
  <div class="inner" style="align-items:center;text-align:center">
    <span class="kicker rv"><i></i> 11 / Финал</span>
    <h1 class="rv" style="--d:.08s">Проверка <em>за 30 секунд</em></h1>
    <p class="lead rv" style="--d:.14s;margin-inline:auto">Демо на сайте: отметьте 5 пунктов и получите индекс готовности — без регистрации и без сохранения данных.</p>
    <div class="qr-final rv" style="--d:.2s">
      <div class="qrbox"></div>
      <div class="linkline" style="justify-content:center"><span class="box">https://glcskl.github.io/eko-norma/index.html</span></div>
    </div>
    <div class="author-line rv" style="--d:.28s;justify-content:center;margin-top:20px"><span>ЭкоНорма BY · учебный проект ЛЭС · 2026</span><span class="sep">·</span><b>Токарь Глеб</b><span class="sep">·</span><b>Христич Даниил</b></div>
  </div>
</section>

<div class="hint">← → / пробел · свайп · клик по точкам</div>
<div class="dots" id="dots"></div>
<div class="nav"><button id="prev" title="Назад">‹</button><button id="next" title="Вперёд">›</button></div>

<script>
(function(){
  var slides=[].slice.call(document.querySelectorAll('.slide'));
  var dots=document.getElementById('dots');
  var counter=document.getElementById('counter');
  slides.forEach(function(s,i){var d=document.createElement('span');d.title='Слайд '+(i+1);
    d.onclick=function(){go(i)};dots.appendChild(d);});
  var ds=[].slice.call(dots.children),cur=0,busy=false;
  function render(){
    slides.forEach(function(s,i){s.classList.toggle('active',i===cur)});
    ds.forEach(function(d,i){d.classList.toggle('on',i===cur)});
    counter.textContent=String(cur+1).padStart(2,'0')+' / '+String(slides.length).padStart(2,'0');
    var inner=slides[cur].querySelector('.inner');if(inner)inner.scrollTop=0;
  }
  function go(n){
    if(busy)return;
    var nn=(n+slides.length)%slides.length;
    if(nn===cur)return;
    busy=true;
    slides[cur].classList.add('leave');
    setTimeout(function(){
      slides.forEach(function(s){s.classList.remove('active','enter')});
      slides[cur].classList.remove('leave');
      cur=nn;
      slides[cur].classList.add('active');
      void slides[cur].offsetWidth;
      slides[cur].classList.add('enter');
      render();
      busy=false;
    },340);
  }
  document.getElementById('next').onclick=function(){go(cur+1)};
  document.getElementById('prev').onclick=function(){go(cur-1)};
  document.addEventListener('keydown',function(e){
    if(['ArrowRight','PageDown',' ','Enter'].indexOf(e.key)>-1){e.preventDefault();go(cur+1)}
    if(['ArrowLeft','PageUp','Backspace'].indexOf(e.key)>-1){e.preventDefault();go(cur-1)}
    if(e.key==='Home'){go(0)}if(e.key==='End'){go(slides.length-1)}
  });
  var tx=null;
  document.addEventListener('touchstart',function(e){tx=e.changedTouches[0].clientX},{passive:true});
  document.addEventListener('touchend',function(e){
    if(tx===null)return;
    var dx=e.changedTouches[0].clientX-tx;
    if(Math.abs(dx)>60){dx<0?go(cur+1):go(cur-1)}
    tx=null;
  },{passive:true});
  render();
})();
</script>
</body>
</html>
"""

page = HTML.replace("__VARS__", VARS).replace("__MAP__", MAP)
with open(OUT, "w", encoding="utf-8") as f:
    f.write(page)

print("SAVED:", OUT)
print("SIZE: %.2f MB" % (os.path.getsize(OUT) / 1048576))
print("QR:", SITE_URL)

PDF = os.path.join(BASE, "presentation.pdf")
try:
    from weasyprint import HTML as PrintHTML

    # WeasyPrint не раскрывает var() в background-image — в печати используем <img> с data URI
    def data_uri(value):
        return value[4:-1] if value.startswith("url(") else value

    print_page = page
    for name, value in (("--font-manrope", FONT),):
        print_page = print_page.replace("var(" + name + ")", value)
    print_page = print_page.replace(
        '<span class="mark" aria-hidden="true"></span>',
        '<img class="mark" src="' + data_uri(LOGO) + '" alt="">',
    )
    print_page = print_page.replace(
        '<div class="photo ph1" role="img" aria-label="Токарь Глеб Максимович"></div>',
        '<img class="photo ph1" src="' + data_uri(PH1) + '" alt="Токарь Глеб Максимович">',
    )
    print_page = print_page.replace(
        '<div class="photo ph2" role="img" aria-label="Христич Даниил Андреевич"></div>',
        '<img class="photo ph2" src="' + data_uri(PH2) + '" alt="Христич Даниил Андреевич">',
    )
    print_page = print_page.replace(
        '<div class="qrbox"></div>',
        '<img class="qrbox" src="' + data_uri(QR) + '" alt="QR-код на сайт проекта">',
    )
    PrintHTML(string=print_page, base_url=BASE).write_pdf(PDF)
    print("PDF: %s (%.2f MB)" % (PDF, os.path.getsize(PDF) / 1048576))
except ImportError:
    print("PDF: пропущено (pip install weasyprint)")
except Exception as exc:
    print("PDF: не удалось собрать —", exc)
