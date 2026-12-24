"""Exporters: self-contained HTML, PDF (Playwright→WeasyPrint→ReportLab), Markdown, JSON."""
from __future__ import annotations

import html
import io
import json
import math
import os
import re
from typing import Dict, List

# --------------------------------------------------------------------------- #
L = {
    "ta": dict(
        rules="தொடர்ச் சாவி விதிகள்", formula="சூத்திரப் பக்கம்",
        vault="இறுதிப் பெட்டகம்",
        mission="பணி", gate="வாயில் — அடிப்படைச் சாவி", step="படி", rule="விதி",
        key="சாவி", steps="அடிப் பாதை", medal="பதக்கம்",
        gold="தங்கம்", silver="வெள்ளி", bronze="வெண்கலம்",
        objective="இலக்கு: சங்கிலியைத் தொடர்ந்து பெட்டகத்தை அடை!",
        warn="⛔ எழுதிய சாவியை அழிக்காதே! விடை புத்தகத்தில் இல்லை — UIC மூலம் சேவையகத்தில் மட்டும் சரிபார்.",
        seal="முத்திரை (சாவிகளின் கூட்டு)", yoursum="உன் கூட்டு", match="பொருந்தியதா?",
        letter="எழுத்து", subtract="கழிக்க", lastkey="கடைசிச் சாவி",
        code="ரகசியச் சொல்", commander="தளபதி",
        hint="குறிப்பு",
        allkeys="அனைத்துச் சாவிகள் (K₀ … Kₙ)", keybook="சாவிப் புத்தகம்",
        keybooknote="ஒவ்வொரு பணிக்கும் வாயில் விடை K₀ முதல் இறுதிச் சாவி வரை அனைத்துச் சாவிகளும் இங்கே ஒரே அட்டவணையில் தொகுக்கப்பட்டுள்ளன.",
        diff="நிலை", secretuse="ரகசியச் சொல் = இறுதி விடை. ஒவ்வொரு பணியின் கடைசிச் சாவியிலிருந்து (A=1 … Z=26) ஒரு எழுத்து — அனைத்துப் பணிகளும் முடிந்த பிறகு மட்டும் இங்கே சரிபார்.",
        grade9note="ஒவ்வொரு வாயில் கேள்வியும் ஒரே படியில் தீர்க்கக்கூடிய தரம் 9 கணக்கு; குறிப்பு வரி கேள்வியிலேயே அச்சிடப்பட்டுள்ளது. கடினத்தன்மை வரைபடத்திலும் விதிகளிலும் மட்டுமே: நீண்ட சங்கிலி, காவலர்கள், ஆறு, தடைகள், குறுகிய படி வரம்பு.",
        formulanote="10 அடிப்படைச் சூத்திரங்கள் — ஒவ்வொன்றும் எடுத்துக்காட்டுடன்",
        levels={"easy": "😌 எளிது", "medium": "⚔️ நடுத்தரம்", "hard": "🔥 கடினம்"},
        mcnt="பணிகள்", lhint="இந்தப் பிரிவில் உள்ள பணிகள், எண் வரிசையிலேயே தீர்க்கவும்.",
        legend="குறியீடுகள்", forest="காடு — பார்வை தடுப்பு", mtn="மலை — தடை",
        river="ஆறு — தடை", bridge="பாலம் — வழி", wall="சுவர் — தடை",
        sight="சிவப்பு — காவலன் பார்வை", vaultc="பெட்டகம் — இலக்கு", you="நீ",
        chainhow="சங்கிலி எப்படி வேலை செய்கிறது?",
        chainexp="ஒவ்வொரு சாவியும் முந்தைய சாவியிலிருந்து பிறக்கும். ஒன்று தவறினால் அடுத்தவை எல்லாம் தவறாகி, நீ தவறான கட்டங்களுக்குச் செல்வாய். உண்மை தெரிவது இறுதியில் மட்டுமே!",
        s1="அடிப்படை", s1d="வாயில் கணக்கைத் தீர்த்து K₀ எழுது.",
        s2="சங்கிலி", s2d="அட்டவணை விதிகளின்படி K₁, K₂ … கணக்கிடு.",
        s3="வழி", s3d="அந்த எண் உள்ள கட்டத்திற்கு வழி வரை. ஒரு கட்டம் = ஒரு அடி.",
        s4="பெட்டகம்", s4d="கடைசிச் சாவிக்குப் பிறகு 🔒 கட்டத்தில் நுழை.",
        nosecret="இந்தப் பக்கத்தை எல்லாப் பணிகளும் முடியும் வரை திறக்காதே!",
        memo="சரிக்குறிப்பு",
        pencil="பென்சில் மட்டும் • பகடை இல்லை • அதிர்ஷ்டம் இல்லை",
        page="பக்கம்", of="/",
        uic="புத்தக UIC", links="இணைப்புகள்",
        howto="எப்படி விளையாடுவது?", inside="இந்தப் புத்தகத்தில் உள்ள பணிகள்",
        fieldnotes="புலக் குறிப்புகள்", score="பதக்க மதிப்பெண்",
        example="எ.கா. — ஒரு பணி", check="தொடங்கும் முன்",
        ex=["வாயில்: 4 × 5 = 20", "K₁ = 20 + 4 = 24", "K₂ = 24 ÷ 2 = 12", "K₃ = 12 − 5 = 7",
            "வழி: YOU → 24 → 12 → 7 → 🔒"],
        ck=["பென்சில் + அழிப்பான் தயார் (சாவியை அழிக்காதே!)", "100% அளவில் அச்சிடு — Fit/Shrink வேண்டாம்",
            "✂ கோட்டில் வெட்டி, பணித் தாள்களைத் தனியாக வை", "UIC-ஐ பத்திரமாக வை — பெட்டகத்திற்கு அது தேவை"],
        wordhint="ரகசியச் சொல் = இறுதி விடை: ஒவ்வொரு பணியின் கடைசிச் சாவியிலிருந்து − கழித்து ஒரு எழுத்து (A=1…Z=26). முடிந்ததும் பெட்டகத்தில் சரிபார்.",
        result="முடிந்ததும்", rfoot="படிகள் ____ · பதக்கம் 🥇 🥈 🥉",
        vaultkick="VERIFY HERE ONLY",
        vaultnote="🔒 இறுதிப் பெட்டகம் (விடைகள்) இந்தப் புத்தகத்தில் இல்லை — புத்தகத்தின் UIC மூலம் சேவையகத்தில் மட்டும் தனியாகப் பெறலாம்.",
    ),
    "en": dict(
        rules="Chain-Key Rules", formula="Formula Sheet",
        vault="Final Vault",
        mission="MISSION", gate="GATE — Base Key", step="Step", rule="Rule",
        key="Key", steps="Step Track", medal="Medal",
        gold="Gold", silver="Silver", bronze="Bronze",
        objective="Objective: follow the chain and reach the vault!",
        warn="⛔ Never erase a written key! No answers in this book — verify separately by UIC (server).",
        seal="Seal (sum of keys)", yoursum="Your sum", match="Match?",
        letter="Letter", subtract="Subtract", lastkey="Last key",
        code="Secret word", commander="Commander",
        hint="Hint",
        allkeys="ALL KEYS (K₀ … Kₙ)", keybook="KEY BOOK",
        keybooknote="Every key for every mission — gate answer K₀ through the last key — is organised in this table.",
        diff="Level", secretuse="The secret word is the final answer: one letter from each mission's last key (A=1 … Z=26). Check it here only after every mission is done.",
        grade9note="Every gate question is a single-step Grade 9 question with its hint printed right below the question. Difficulty comes only from the map and rules: longer chain, guards, river, obstacles and a tighter step limit.",
        formulanote="10 basic formulas — each with a worked example",
        levels={"easy": "😌 EASY", "medium": "⚔️ MEDIUM", "hard": "🔥 HARD"},
        mcnt="Missions", lhint="Solve the missions in this section, in number order.",
        legend="Legend", forest="Forest — blocks sight", mtn="Mountain — blocked",
        river="River — blocked", bridge="Bridge — cross", wall="Wall — blocked",
        sight="Red — guard sight", vaultc="Vault — goal", you="YOU",
        chainhow="How does the chain work?",
        chainexp="Each key is born from the previous key. One mistake corrupts every later key and sends you to wrong cells — and you only discover it at the very end!",
        s1="Base", s1d="Solve the gate question, write K₀.",
        s2="Chain", s2d="Compute K₁, K₂ … using the table rules.",
        s3="Route", s3d="Draw a path to the cell bearing that number. One cell = one step.",
        s4="Vault", s4d="After the last key, enter the 🔒 cell.",
        nosecret="Do NOT open this page until every mission is finished!",
        memo="Scratch notes",
        pencil="Pencil only • No dice • No luck",
        page="Page", of="/",
        uic="BOOK UIC", links="links",
        howto="How to play?", inside="Missions in this book",
        fieldnotes="Field notes", score="Medal scoring",
        example="EXAMPLE — one mission", check="Before you start",
        ex=["Gate: 4 × 5 = 20", "K₁ = 20 + 4 = 24", "K₂ = 24 ÷ 2 = 12", "K₃ = 12 − 5 = 7",
            "Route: YOU → 24 → 12 → 7 → 🔒"],
        ck=["Pencil + eraser ready (never erase a key!)", "Print at 100% — no fit-to-page shrinking",
            "Cut sheets on the ✂ lines, keep them together", "Keep your UIC safe — you need it for the Vault"],
        wordhint="Secret word = the final answer: subtract to get one letter from each mission's last key (A=1 … Z=26). Verify it in the Vault when done.",
        result="When done", rfoot="Steps ____ · Medal 🥇 🥈 🥉",
        vaultkick="VERIFY HERE ONLY",
        vaultnote="🔒 The Vault (answers) is not in this book — retrieve it separately on the server with this book's UIC.",
    ),
}

# Grade-9 formula sheet — one row per gate topic with a worked example.
# Every gate question in the book is a single-step application of one of these.
FORMULAS = [
    dict(name_ta="சதவீதம்", name_en="Percentage",
         f_ta="N இன் p% = (p ÷ 100) × N", f_en="p% of N = (p ÷ 100) × N",
         ex_ta="எ.கா. 80 இன் 25% = (25 ÷ 100) × 80 = 20",
         ex_en="e.g. 25% of 80 = (25 ÷ 100) × 80 = 20"),
    dict(name_ta="சராசரி", name_en="Mean",
         f_ta="சராசரி = (எண்களின் கூட்டல்) ÷ (எண்களின் எண்ணிக்கை)", f_en="mean = sum of numbers ÷ how many numbers",
         ex_ta="எ.கா. 4, 7, 13 → சராசரி = (4 + 7 + 13) ÷ 3 = 8",
         ex_en="e.g. 4, 7, 13 → mean = (4 + 7 + 13) ÷ 3 = 8"),
    dict(name_ta="பிதாகரஸ் தேற்றம்", name_en="Pythagoras",
         f_ta="செங்கோண முக்கோணம்: a² + b² = c² (c = கர்ணம்)", f_en="Right-angled triangle: a² + b² = c² (c = hypotenuse)",
         ex_ta="எ.கா. பக்கங்கள் 6, 8 → c² = 36 + 64 = 100 → c = 10",
         ex_en="e.g. legs 6, 8 → c² = 36 + 64 = 100 → c = 10"),
    dict(name_ta="சுட்டிகள்", name_en="Indices",
         f_ta="a^m × a^n = a^(m+n) ; a^m ÷ a^n = a^(m−n)", f_en="a^m × a^n = a^(m+n) ; a^m ÷ a^n = a^(m−n)",
         ex_ta="எ.கா. 2^3 × 2^1 = 2^(3+1) = 2^4 → k = 4",
         ex_en="e.g. 2^3 × 2^1 = 2^(3+1) = 2^4 → k = 4"),
    dict(name_ta="முற்றொருமைகள்", name_en="Identities",
         f_ta="(x+a)(x−a) = x² − a² ; (x+a)² = x² + 2ax + a²", f_en="(x+a)(x−a) = x² − a² ; (x+a)² = x² + 2ax + a²",
         ex_ta="எ.கா. (x+5)(x−5) = x² − 25 ; (x+4)² = x² + 8x + 16",
         ex_en="e.g. (x+5)(x−5) = x² − 25 ; (x+4)² = x² + 8x + 16"),
    dict(name_ta="நேரியல் சமன்பாடு", name_en="Linear equation",
         f_ta="ax + b = c → x = (c − b) ÷ a", f_en="ax + b = c → x = (c − b) ÷ a",
         ex_ta="எ.கா. 3x + 4 = 22 → x = (22 − 4) ÷ 3 = 6",
         ex_en="e.g. 3x + 4 = 22 → x = (22 − 4) ÷ 3 = 6"),
    dict(name_ta="வேகம், தூரம், நேரம்", name_en="Speed, distance, time",
         f_ta="வேகம் = தூரம் ÷ நேரம் ; தூரம் = வேகம் × நேரம் ; நேரம் = தூரம் ÷ வேகம்", f_en="speed = distance ÷ time ; distance = speed × time ; time = distance ÷ speed",
         ex_ta="எ.கா. 60 km, 4 மணி → வேகம் = 60 ÷ 4 = 15 km/h ; 60 km at 15 km/h → 4 மணி",
         ex_en="e.g. 60 km in 4 h → speed = 60 ÷ 4 = 15 km/h ; 60 km at 15 km/h → 4 h"),
    dict(name_ta="வட்டத்தின் சுற்றளவு", name_en="Circumference",
         f_ta="C = 2 × π × r  (π = 22/7)", f_en="C = 2 × π × r  (π = 22/7)",
         ex_ta="எ.கா. r = 7 cm → C = 2 × (22/7) × 7 = 44 cm",
         ex_en="e.g. r = 7 cm → C = 2 × (22/7) × 7 = 44 cm"),
    dict(name_ta="அளவுத்திட்டம்", name_en="Scale",
         f_ta="1 : 50 000 → 1 cm = 0.5 km (100 000 cm = 1 km)", f_en="1 : 50 000 → 1 cm = 0.5 km (100 000 cm = 1 km)",
         ex_ta="எ.கா. 8 cm → 8 × 50 000 = 400 000 cm = 4 km",
         ex_en="e.g. 8 cm → 8 × 50 000 = 400 000 cm = 4 km"),
    dict(name_ta="பிரதியிடுதல்", name_en="Substitution",
         f_ta="x, y மதிப்புகளை கோவையில் பிரதியிடுக", f_en="Put the given x and y values into the expression",
         ex_ta="எ.கா. x = 4, y = 3 → 2x + 5y = 2(4) + 5(3) = 23",
         ex_en="e.g. x = 4, y = 3 → 2x + 5y = 2(4) + 5(3) = 23"),
]


def _formula_name(f, lang):
    return f["name_ta"] if lang == "ta" else f["name_en"]


def _formula_text(f, lang):
    return f["f_ta"] if lang == "ta" else f["f_en"]


def _formula_ex(f, lang):
    return f["ex_ta"] if lang == "ta" else f["ex_en"]

THEMES = {
    "light": dict(bg="#f5edda", ink="#2a2e21", ink2="#5b5d47", red="#cf3b32",
                  amber="#c98a12", olive="#4c6130", card="#fbf6e8", line="#2a2e21",
                  grass="#b9c37e", dot="#9ba662", forest="#8cae57", tree="#3d6a33",
                  mtn="#c4baa6", mtn2="#7c7466", water="#88b2d6", wave="#4a7fb5",
                  bridge="#d0a86c", plank="#8b6c40", wall="#c9c2b0", sight="#e8483f"),
    "dark": dict(bg="#161d10", ink="#f0e7d2", ink2="#c8b78a", red="#ff6a5e",
                 amber="#f0a91f", olive="#93e88a", card="#1e2718", line="#4c6130",
                 grass="#3d4a2c", dot="#4e5c38", forest="#33452a", tree="#7fbf5e",
                 mtn="#4a463c", mtn2="#8d8676", water="#2c4763", wave="#6fa8dc",
                 bridge="#6b5334", plank="#c8a06a", wall="#4a4a44", sight="#ff6a5e"),
    "ink": dict(bg="#ffffff", ink="#1a1a1a", ink2="#555555", red="#b02a22",
                amber="#8a6a10", olive="#3d5226", card="#fbfbfb", line="#1a1a1a",
                grass="#f4f2ea", dot="#ded9c8", forest="#eef0e6", tree="#7d9464",
                mtn="#f1efe8", mtn2="#a9a190", water="#eef3f8", wave="#a3bcd2",
                bridge="#f6efe2", plank="#c3aa80", wall="#f0f0ec", sight="#d98b86"),
}


def _t(book):
    return L["ta" if book.get("lang") == "ta" else "en"]


def _q(m, lang):
    return m["base"]["q_ta"] if lang == "ta" else m["base"]["q_en"]


def _hint(m, lang):
    return m["base"].get("hint_ta" if lang == "ta" else "hint_en", "") or ""


def _name(m, lang):
    return m["name_ta"] if lang == "ta" else m["name_en"]


def _coord(p):
    return f"{'ABCDEFGH'[p[0]]}{p[1] + 1}"


def uic_display(uic) -> str:
    """Format a 12-hex book UIC as XXXX-XXXX-XXXX for display."""
    s = re.sub(r"[^0-9a-fA-F]", "", str(uic or "")).upper()
    return f"{s[:4]}-{s[4:8]}-{s[8:12]}" if len(s) == 12 else s


def _uic(book) -> str:
    return uic_display(book.get("uic") or "") or "—"


# --------------------------------------------------------------------------- #
#  SVG map
# --------------------------------------------------------------------------- #
def map_svg(m: dict, th: dict, cs: int = 62, show_solution=False) -> str:
    """Stylised tactical map: framed card, textured grass, rich terrain icons."""
    n = m["n"]
    pad = 27
    fx = 7
    side = cs * n + 2 * (pad - fx)
    W = side + 2 * fx
    H = W
    cells = {(c["x"], c["y"]): c for c in m["cells"]}
    uid = re.sub(r"[^A-Za-z0-9]", "", f"{m.get('no', 'm')}{n}{m['start'][0]}{m['start'][1]}{m['vault'][0]}{m['vault'][1]}")
    f1 = lambda v: f"{v:.1f}"
    s = [f'<svg viewBox="0 0 {W} {H}" class="mapsvg" xmlns="http://www.w3.org/2000/svg">']
    # ---- defs: grass texture + water waves
    s.append(
        "<defs>"
        f'<pattern id="gp{uid}" width="16" height="16" patternUnits="userSpaceOnUse">'
        f'<circle cx="4" cy="5" r="1.1" fill="{th["dot"]}" opacity=".75"/>'
        f'<circle cx="12.5" cy="12.5" r="1" fill="{th["dot"]}" opacity=".55"/>'
        f'<path d="M9.6 4.2l1.6 2.2M11.2 4.2l-1.6 2.2" stroke="{th["dot"]}" stroke-width="1" stroke-linecap="round" opacity=".7"/>'
        "</pattern>"
        f'<pattern id="wp{uid}" width="18" height="12" patternUnits="userSpaceOnUse">'
        f'<path d="M0 6q4.5 -3.4 9 0t9 0" fill="none" stroke="{th["wave"]}" stroke-width="1.6" stroke-linecap="round" opacity=".7"/>'
        "</pattern>"
        "</defs>")
    # ---- outer card frame (shadow, card, inner line, amber corner ticks)
    s.append(f'<rect x="{fx+2.5}" y="{fx+2.5}" width="{side}" height="{side}" rx="13" fill="{th["line"]}" opacity=".2"/>')
    s.append(f'<rect x="{fx}" y="{fx}" width="{side}" height="{side}" rx="13" fill="{th["card"]}" stroke="{th["line"]}" stroke-width="2.6"/>')
    s.append(f'<rect x="{fx+4}" y="{fx+4}" width="{side-8}" height="{side-8}" rx="3" fill="none" stroke="{th["line"]}" stroke-width="1" opacity=".25"/>')
    bl = 12
    ic = fx + 4
    ir = fx + side - 4
    for (cx_, cy_, dx, dy) in ((ic, ic, 1, 1), (ir, ic, -1, 1), (ic, ir, 1, -1), (ir, ir, -1, -1)):
        s.append(f'<path d="M{cx_+dx*bl} {cy_}H{cx_+dx*3}V{cy_+dy*bl}" fill="none" stroke="{th["amber"]}" '
                 f'stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>')
    # ---- board (grass + texture)
    x0 = y0 = pad
    gs = cs * n
    s.append(f'<rect x="{x0}" y="{y0}" width="{gs}" height="{gs}" fill="{th["grass"]}"/>')
    s.append(f'<rect x="{x0}" y="{y0}" width="{gs}" height="{gs}" fill="url(#gp{uid})"/>')
    # ---- terrain + markers
    for (x, y), c in cells.items():
        X, Y = pad + x * cs, pad + y * cs
        t = c["terrain"]
        if t == "forest":
            s.append(f'<rect x="{X}" y="{Y}" width="{cs}" height="{cs}" fill="{th["forest"]}"/>')
            s.append(f'<rect x="{X}" y="{Y}" width="{cs}" height="{cs}" fill="url(#gp{uid})" opacity=".5"/>')
            for (ox, oy, sc) in ((0.25, 0.80, 0.46), (0.76, 0.44, 0.32)):
                bx, by, k = X + ox * cs, Y + oy * cs, cs * sc
                s.append(f'<rect x="{f1(bx-k*.12)}" y="{f1(by)}" width="{f1(k*.24)}" height="{f1(k*.24)}" rx="{f1(k*.05)}" fill="{th["plank"]}"/>')
                s.append(f'<path d="M{f1(bx)} {f1(by-k*.86)}L{f1(bx-k*.46)} {f1(by-k*.06)}H{f1(bx+k*.46)}Z" fill="{th["tree"]}"/>')
                s.append(f'<path d="M{f1(bx)} {f1(by-k*1.12)}L{f1(bx-k*.32)} {f1(by-k*.46)}H{f1(bx+k*.32)}Z" fill="{th["tree"]}" opacity=".78"/>')
        elif t == "mtn":
            s.append(f'<rect x="{X}" y="{Y}" width="{cs}" height="{cs}" fill="{th["mtn"]}"/>')
            s.append(f'<path d="M{f1(X+cs*.04)} {f1(Y+cs*.88)}L{f1(X+cs*.36)} {f1(Y+cs*.24)}L{f1(X+cs*.56)} {f1(Y+cs*.56)}'
                     f'L{f1(X+cs*.68)} {f1(Y+cs*.42)}L{f1(X+cs*.96)} {f1(Y+cs*.88)}Z" fill="{th["mtn2"]}"/>')
            s.append(f'<path d="M{f1(X+cs*.275)} {f1(Y+cs*.40)}L{f1(X+cs*.36)} {f1(Y+cs*.24)}L{f1(X+cs*.445)} {f1(Y+cs*.40)}'
                     f'L{f1(X+cs*.39)} {f1(Y+cs*.36)}L{f1(X+cs*.34)} {f1(Y+cs*.42)}L{f1(X+cs*.31)} {f1(Y+cs*.37)}Z" '
                     f'fill="{th["card"]}" opacity=".85"/>')
            s.append(f'<path d="M{f1(X+cs*.625)} {f1(Y+cs*.54)}L{f1(X+cs*.68)} {f1(Y+cs*.42)}L{f1(X+cs*.735)} {f1(Y+cs*.54)}'
                     f'L{f1(X+cs*.69)} {f1(Y+cs*.51)}Z" fill="{th["card"]}" opacity=".7"/>')
        elif t in ("river", "bridge"):
            s.append(f'<rect x="{X}" y="{Y}" width="{cs}" height="{cs}" fill="{th["water"]}"/>')
            s.append(f'<rect x="{X}" y="{Y}" width="{cs}" height="{cs}" fill="url(#wp{uid})"/>')
            if t == "bridge":
                s.append(f'<rect x="{f1(X+cs*.27)}" y="{f1(Y+cs*.05)}" width="{f1(cs*.46)}" height="{f1(cs*.9)}" '
                         f'rx="{f1(cs*.05)}" fill="{th["bridge"]}" stroke="{th["plank"]}" stroke-width="1.4"/>')
                for k in range(1, 5):
                    s.append(f'<path d="M{f1(X+cs*.29)} {f1(Y+cs*(.05+.9*k/5))}h{f1(cs*.42)}" stroke="{th["plank"]}" stroke-width="1.5" opacity=".8"/>')
                s.append(f'<path d="M{f1(X+cs*.27)} {f1(Y+cs*.10)}V{f1(Y+cs*.90)}M{f1(X+cs*.73)} {f1(Y+cs*.10)}V{f1(Y+cs*.90)}" '
                         f'stroke="{th["plank"]}" stroke-width="2.4" stroke-linecap="round"/>')
        elif t == "wall":
            s.append(f'<rect x="{X}" y="{Y}" width="{cs}" height="{cs}" fill="{th["wall"]}"/>')
            for k in range(1, 4):
                s.append(f'<path d="M{X} {f1(Y+cs*k/4)}h{cs}" stroke="{th["ink2"]}" stroke-width="1.3" opacity=".5"/>')
            for k in range(4):
                off = cs * (.25 if k % 2 == 0 else .5)
                for ox in (off, off + cs * .5):
                    if ox < cs:
                        s.append(f'<path d="M{f1(X+ox)} {f1(Y+cs*k/4)}v{f1(cs/4)}" stroke="{th["ink2"]}" stroke-width="1.3" opacity=".5"/>')
        if c["sight"]:
            s.append(f'<rect x="{f1(X+1.5)}" y="{f1(Y+1.5)}" width="{f1(cs-3)}" height="{f1(cs-3)}" rx="3" fill="{th["sight"]}" opacity=".2"/>')
            s.append(f'<rect x="{f1(X+4)}" y="{f1(Y+4)}" width="{f1(cs-8)}" height="{f1(cs-8)}" rx="2" fill="none" '
                     f'stroke="{th["red"]}" stroke-width="1.8" stroke-dasharray="5 3.5"/>')
        if t == "guard":
            gx_, gy_ = X + cs / 2, Y + cs / 2
            s.append(f'<circle cx="{f1(gx_)}" cy="{f1(gy_)}" r="{f1(cs*.3)}" fill="{th["red"]}" opacity=".16"/>')
            s.append(f'<path d="M{f1(gx_)} {f1(gy_-cs*.28)}L{f1(gx_+cs*.22)} {f1(gy_-cs*.17)}V{f1(gy_+cs*.04)}'
                     f'Q{f1(gx_+cs*.21)} {f1(gy_+cs*.2)} {f1(gx_)} {f1(gy_+cs*.28)}'
                     f'Q{f1(gx_-cs*.21)} {f1(gy_+cs*.2)} {f1(gx_-cs*.22)} {f1(gy_+cs*.04)}V{f1(gy_-cs*.17)}Z" '
                     f'fill="{th["red"]}" stroke="{th["card"]}" stroke-width="1.6"/>')
            s.append(f'<text x="{f1(gx_)}" y="{f1(gy_+cs*.1)}" text-anchor="middle" font-size="{f1(cs*.3)}" '
                     f'font-weight="900" fill="{th["card"]}">!</text>')
        if (x, y) == tuple(m["start"]):
            s.append(f'<rect x="{X}" y="{Y}" width="{cs}" height="{cs}" fill="{th["olive"]}" opacity=".3"/>')
            s.append(f'<circle cx="{f1(X+cs/2)}" cy="{f1(Y+cs*.35)}" r="{f1(cs*.155)}" fill="{th["olive"]}" stroke="{th["card"]}" stroke-width="1.6"/>')
            s.append(f'<circle cx="{f1(X+cs/2)}" cy="{f1(Y+cs*.35)}" r="{f1(cs*.055)}" fill="{th["card"]}"/>')
            s.append(f'<rect x="{f1(X+cs*.13)}" y="{f1(Y+cs*.59)}" width="{f1(cs*.74)}" height="{f1(cs*.25)}" rx="{f1(cs*.125)}" fill="{th["olive"]}"/>')
            s.append(f'<text x="{f1(X+cs/2)}" y="{f1(Y+cs*.765)}" text-anchor="middle" font-size="{f1(cs*.17)}" '
                     f'font-weight="900" fill="{th["card"]}" letter-spacing=".5">YOU</text>')
        elif (x, y) == tuple(m["vault"]):
            s.append(f'<rect x="{X}" y="{Y}" width="{cs}" height="{cs}" fill="{th["red"]}" opacity=".16"/>')
            s.append(f'<circle cx="{f1(X+cs/2)}" cy="{f1(Y+cs*.52)}" r="{f1(cs*.36)}" fill="{th["red"]}" opacity=".13"/>')
            s.append(f'<path d="M{f1(X+cs*.36)} {f1(Y+cs*.45)}V{f1(Y+cs*.33)}a{f1(cs*.14)} {f1(cs*.14)} 0 0 1 {f1(cs*.28)} 0V{f1(Y+cs*.45)}" '
                     f'fill="none" stroke="{th["red"]}" stroke-width="{f1(cs*.075)}" stroke-linecap="round"/>')
            s.append(f'<rect x="{f1(X+cs*.27)}" y="{f1(Y+cs*.42)}" width="{f1(cs*.46)}" height="{f1(cs*.34)}" rx="{f1(cs*.07)}" fill="{th["red"]}"/>')
            s.append(f'<circle cx="{f1(X+cs/2)}" cy="{f1(Y+cs*.56)}" r="{f1(cs*.048)}" fill="{th["card"]}"/>')
            s.append(f'<rect x="{f1(X+cs*.485)}" y="{f1(Y+cs*.58)}" width="{f1(cs*.03)}" height="{f1(cs*.08)}" fill="{th["card"]}"/>')
            s.append(f'<rect x="{f1(X+cs*.2)}" y="{f1(Y+cs*.79)}" width="{f1(cs*.6)}" height="{f1(cs*.1)}" rx="{f1(cs*.03)}" '
                     f'fill="{th["card"]}" stroke="{th["red"]}" stroke-width="1.2"/>')
        elif c["num"] is not None:
            s.append(f'<text x="{f1(X+cs/2)}" y="{f1(Y+cs*.63)}" text-anchor="middle" font-size="{f1(cs*.36)}" '
                     f'font-weight="800" fill="{th["ink"]}" stroke="{th["card"]}" stroke-width="{f1(cs*.075)}" '
                     f'stroke-linejoin="round" paint-order="stroke">{c["num"]}</text>')
    # ---- grid + board border
    for i in range(n + 1):
        s.append(f'<path d="M{x0+i*cs} {y0}V{y0+gs}M{x0} {y0+i*cs}H{x0+gs}" stroke="{th["line"]}" '
                 f'stroke-opacity=".26" stroke-width="1" fill="none"/>')
    s.append(f'<rect x="{x0}" y="{y0}" width="{gs}" height="{gs}" fill="none" stroke="{th["line"]}" stroke-width="2"/>')
    # ---- coordinates
    lf = f1(max(10.0, cs * 0.2))
    for i in range(n):
        s.append(f'<text x="{f1(x0+i*cs+cs/2)}" y="{pad-6}" text-anchor="middle" font-size="{lf}" '
                 f'font-weight="800" fill="{th["ink2"]}">{"ABCDEFGH"[i]}</text>')
        s.append(f'<text x="{pad-10}" y="{f1(y0+i*cs+cs/2+4)}" text-anchor="middle" font-size="{lf}" '
                 f'font-weight="800" fill="{th["ink2"]}">{i+1}</text>')
    # ---- solution route (optional)
    if show_solution:
        pts = " ".join(f1(pad + p[0] * cs + cs / 2) + "," + f1(pad + p[1] * cs + cs / 2)
                       for p in [m["start"]] + m["path"] + [m["vault"]])
        s.append(f'<polyline points="{pts}" fill="none" stroke="{th["card"]}" stroke-width="8" stroke-linecap="round" stroke-linejoin="round" opacity=".8"/>')
        s.append(f'<polyline points="{pts}" fill="none" stroke="{th["amber"]}" stroke-width="4.5" stroke-linecap="round" stroke-linejoin="round" opacity=".95"/>')
    # ---- guard sight arrows
    for g in m["guards"]:
        gx_, gy_ = pad + g["x"] * cs + cs / 2, pad + g["y"] * cs + cs / 2
        dx, dy = g["dx"], g["dy"]
        s.append(f'<path d="M{f1(gx_+dx*cs*.16)} {f1(gy_+dy*cs*.16)}L{f1(gx_+dx*cs*.36)} {f1(gy_+dy*cs*.36)}" '
                 f'stroke="{th["red"]}" stroke-width="3" stroke-linecap="round"/>')
        px_, py_ = -dy, dx
        tip = (gx_ + dx * cs * .48, gy_ + dy * cs * .48)
        b1 = (gx_ + dx * cs * .27 + px_ * cs * .085, gy_ + dy * cs * .27 + py_ * cs * .085)
        b2 = (gx_ + dx * cs * .27 - px_ * cs * .085, gy_ + dy * cs * .27 - py_ * cs * .085)
        s.append(f'<path d="M{f1(tip[0])} {f1(tip[1])}L{f1(b1[0])} {f1(b1[1])}L{f1(b2[0])} {f1(b2[1])}Z" fill="{th["red"]}"/>')
    s.append("</svg>")
    return "".join(s)


# --------------------------------------------------------------------------- #
#  HTML
# --------------------------------------------------------------------------- #
CSS = """
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:'Noto Sans Tamil','Nirmala UI','Latha',system-ui,sans-serif;background:#2b2f26;color:var(--ink)}
.page{width:210mm;height:297mm;background:var(--bg);color:var(--ink);margin:10mm auto;padding:15mm 16mm 12mm;
 display:flex;flex-direction:column;position:relative;overflow:hidden;box-shadow:0 10px 40px rgba(0,0,0,.4);
 -webkit-print-color-adjust:exact;print-color-adjust:exact}
.ph{display:flex;justify-content:space-between;align-items:flex-end;border-bottom:3px solid var(--line);padding-bottom:7px;margin-bottom:10px}
.ph h2{font-size:23px;font-weight:900}
.kick{font-size:10px;letter-spacing:.24em;text-transform:uppercase;color:var(--red);font-weight:800}
.pf{margin-top:auto;padding-top:8px;border-top:1.5px solid var(--line);display:flex;justify-content:space-between;
 font-size:9px;letter-spacing:.18em;color:var(--ink2);font-weight:700}
.brief{border-left:4px solid var(--amber);background:var(--card);padding:8px 12px;margin-bottom:9px;font-size:12px;border-radius:0 8px 8px 0}
.sheet{padding:9mm 10mm 7mm}
.mslot{flex:none;height:calc(50% - 8px);min-height:0;display:flex;flex-direction:column}
.cut{flex:none;position:relative;height:16px}
.cut:before{content:"";position:absolute;left:0;right:0;top:50%;border-top:1.5px dashed var(--ink2);opacity:.55}
.cut span{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);background:var(--bg);padding:0 8px;
 font-size:8px;font-weight:800;letter-spacing:.2em;color:var(--ink2);white-space:nowrap}
.mph{display:flex;align-items:baseline;gap:7px;border-bottom:2px solid var(--line);padding-bottom:3px;margin-bottom:4px}
.mph .mkick{font-size:8px;letter-spacing:.14em;color:var(--red);font-weight:800;white-space:nowrap}
.mph .mtitle{font-size:14.5px;font-weight:900;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0}
.mph .mmeta{margin-left:auto;font-size:8px;font-weight:800;color:var(--ink2);white-space:nowrap}
.mbrief{font-size:9.5px;line-height:1.25;border-left:3px solid var(--amber);background:var(--card);padding:3px 8px;
 margin-bottom:5px;border-radius:0 6px 6px 0}
.mrow{flex:1;min-height:0;display:flex;gap:9px}
.mmap{flex:0 0 55%;min-width:0;display:flex;align-items:center;justify-content:center;overflow:hidden}
.mmap svg{height:100%;width:auto;max-width:100%;display:block}
.mcol{flex:1;min-width:0;display:flex;flex-direction:column;gap:5px}
.mgate{display:flex;gap:8px;align-items:center;border:2px solid var(--line);border-radius:8px;padding:3px 8px;background:var(--card)}
.mgate .gt{flex:1;min-width:0}
.mgate small{display:block;font-size:8px;letter-spacing:.12em;color:var(--red);font-weight:800}
.mgate p{font-size:10.8px;font-weight:700;line-height:1.18}
.mgate .ghint{display:block;font-size:7.8px;line-height:1.18;font-weight:700;color:var(--ink2);margin-top:2px}
.mgate .abox{border:2px solid var(--red);border-radius:6px;min-width:50px;height:30px;padding:0 4px;display:flex;
 align-items:center;justify-content:center;font-size:8.5px;font-weight:800;color:var(--red);text-align:center;
 background:var(--bg);flex:none}
.mslot table{width:90%;margin:0 auto;table-layout:fixed;font-size:9px}
.mslot th{font-size:7.5px;padding:2px 3px;letter-spacing:.05em}
.mslot td{padding:1px 3px}
.mslot td.wr{height:25px}
.mslot td.rule{font-size:9.5px;font-weight:800}
.mslot .warn{border-width:1.5px;border-radius:6px;padding:3px 6px;font-size:8.5px;font-weight:700;margin-top:0}
.msteps{display:flex;align-items:center;gap:6px}
.msteps b{font-size:8.5px;font-weight:900;white-space:nowrap}
.msteps .track{margin-top:0;gap:2px;flex-wrap:nowrap}
.msteps .track i{width:11px;height:11px;border-width:1.5px;border-radius:3px}
.mmed{display:flex;gap:9px;list-style:none;font-size:8.5px;font-weight:700;flex-wrap:wrap}
.mmed li{padding:0}
.mres{margin-top:auto;display:flex;align-items:center;justify-content:space-between;gap:8px;border:1.5px dashed var(--ink2);border-radius:7px;padding:3px 8px;font-size:8.5px;font-weight:800;color:var(--ink2);white-space:nowrap;background:var(--card)}
.mres b{color:var(--ink);font-size:8.5px}
.mpf{margin-top:auto;border-top:1px dotted var(--ink2);padding-top:2px;display:flex;justify-content:space-between;
 font-size:7.5px;letter-spacing:.12em;color:var(--ink2);font-weight:800}
table{width:100%;border-collapse:collapse;font-size:11.5px}
th{background:var(--ink);color:var(--bg);font-size:9.5px;letter-spacing:.1em;padding:5px 4px}
td{border:1.4px solid var(--ink2);padding:4px 3px;text-align:center;background:var(--card)}
td.wr{background:var(--bg);height:25px}
td.rule{font-weight:800;font-size:12.5px}
tr.vault td{background:var(--card);font-weight:900}
.warn{border:2px dashed var(--red);border-radius:8px;padding:7px 10px;font-size:10.5px;font-weight:700;color:var(--red);margin-top:8px}
.track{display:flex;gap:3px;flex-wrap:wrap;margin-top:5px}
.track i{width:16px;height:16px;border:2px solid var(--line);border-radius:4px;background:var(--bg)}
.leg{display:flex;flex-wrap:wrap;gap:5px;margin-top:8px}
.leg span{font-size:9.2px;font-weight:700;border:1.2px solid var(--ink2);border-radius:6px;padding:2px 6px;background:var(--card)}
h3.sec{font-size:15px;font-weight:900;margin:10px 0 7px;border-bottom:2px dotted var(--ink2);padding-bottom:4px}
.cards{display:grid;grid-template-columns:repeat(4,1fr);gap:9px}
.card{border:2px solid var(--line);border-radius:10px;padding:9px 10px;background:var(--card);position:relative}
.card .n{position:absolute;top:-11px;left:9px;width:23px;height:23px;border-radius:50%;background:var(--red);color:#fff;
 display:flex;align-items:center;justify-content:center;font-size:11px;font-weight:900}
.card b{display:block;font-size:12.5px;margin:5px 0 4px}.card p{font-size:10.5px;color:var(--ink2)}
.cover{display:flex;flex-direction:column;gap:7px;padding:11mm 11mm 8mm;text-align:left;
 background-image:linear-gradient(135deg,transparent 0 68%,var(--card) 68% 100%)}
.page.cover:before{content:"";position:absolute;inset:5mm;border:2.2px solid var(--line);border-radius:11px;pointer-events:none}
.page.cover:after{content:"";position:absolute;inset:6.4mm;border:1px solid var(--ink2);border-radius:7px;opacity:.4;pointer-events:none}
.cover>*{position:relative;z-index:1}
.cv-top{display:flex;align-items:center;justify-content:space-between;gap:10px}
.cv-brand{display:flex;align-items:center;gap:9px;min-width:0}
.cv-badge{width:38px;height:38px;border-radius:10px;background:linear-gradient(135deg,var(--amber),var(--red));
 color:#0c1109;display:grid;place-items:center;font-size:17px;font-weight:900;flex:none;letter-spacing:-.02em}
.cv-brand b{display:block;font-size:14px;letter-spacing:.14em;line-height:1.1}
.cv-brand span{font-size:8px;letter-spacing:.1em;color:var(--ink2);font-weight:700}
.cv-uic{background:var(--ink);color:var(--bg);border-radius:9px;padding:5px 12px 6px;text-align:right;flex:none}
.cv-uic small{display:block;font-size:7.5px;letter-spacing:.2em;color:var(--amber);font-weight:800}
.cv-uic b{font-size:15px;letter-spacing:.1em;font-family:'Consolas','Courier New',monospace}
.cv-hero{margin-top:4px}
.cv-kicker{font-size:9.5px;font-weight:800;letter-spacing:.24em;color:var(--red)}
.cv-hero h1{font-size:50px;font-weight:900;line-height:1.04;margin:5px 0 7px;overflow-wrap:anywhere}
.cv-rule{display:flex;align-items:center;gap:8px;margin:2px 0 8px}
.cv-rule i{flex:1;height:3px;background:linear-gradient(90deg,var(--amber),var(--red) 55%,transparent);border-radius:2px;max-width:330px}
.cv-rule span{color:var(--amber);font-size:13px;line-height:1}
.cv-sub{font-size:16px;color:var(--ink2);font-weight:600;max-width:160mm}
.cv-chain{display:flex;align-items:center;gap:6px;flex-wrap:wrap}
.cv-chip{border:2px solid var(--line);border-radius:8px;padding:4px 11px;background:var(--card);font-size:12.5px;font-weight:800;white-space:nowrap}
.cv-chip b{color:var(--red)}
.cv-chip.lock{border-color:var(--red);color:var(--red)}
.cv-chain em{font-style:normal;font-weight:900;color:var(--red);font-size:15px}
.cv-h{display:flex;align-items:baseline;justify-content:space-between;gap:8px;margin-bottom:4px}
.cv-hlabel{font-size:9px;letter-spacing:.18em;font-weight:900;color:var(--red);border-left:3px solid var(--amber);padding-left:6px;text-transform:uppercase}
.cv-cnt{font-size:8px;font-weight:700;color:var(--ink2);white-space:nowrap}
.cv-steps{display:grid;grid-template-columns:repeat(4,1fr);gap:6px}
.cv-step{display:flex;gap:6px;align-items:flex-start;background:var(--card);border:1.5px solid var(--line);border-radius:9px;padding:5px 7px;min-width:0}
.cv-n{flex:none;width:18px;height:18px;border-radius:50%;background:var(--red);color:#fff;display:grid;place-items:center;font-size:10px;font-weight:900}
.cv-step b{display:block;font-size:10.5px;line-height:1.15}
.cv-step p{font-size:8.4px;line-height:1.2;color:var(--ink2);margin-top:1px}
.cv-mid{display:flex;gap:8px;flex:1 1 auto;min-height:0;margin-top:2px}
.cv-card{background:var(--card);border:1.8px solid var(--line);border-radius:11px;padding:7px 10px;min-width:0;min-height:0;display:flex;flex-direction:column;overflow:hidden}
.cv-index{flex:1.6}.cv-notes{flex:1;gap:7px;justify-content:space-between}
.cv-ix{flex:100 1 auto;min-height:0;display:grid;grid-template-columns:1fr;gap:0 12px;overflow:hidden}
.cv-ix.two{grid-template-columns:1fr 1fr}
.ixm{flex:none;display:flex;gap:2px}
.ixm i{width:9px;height:9px;border-radius:50%;border:1.4px solid var(--ink2);opacity:.85}
.ixm i.g{border-color:#c98a12}.ixm i.s{border-color:#8a8f98}.ixm i.b{border-color:#a0602f}
.cv-word{flex:1 0 auto;display:flex;flex-direction:column;justify-content:center;border-top:1.5px dashed var(--ink2);margin-top:5px;padding-top:5px;min-height:0}
.cv-wordbx{display:flex;flex-wrap:wrap;gap:4px;justify-content:center;margin-top:5px}
.cv-wordbx i{position:relative;width:25px;height:28px;border:2px solid var(--ink);border-radius:5px;background:var(--bg);flex:none}
.cv-wordbx i em{position:absolute;top:1px;left:3px;font-style:normal;font-size:6.2px;font-weight:900;color:var(--ink2);line-height:1;font-family:system-ui,sans-serif}
.cv-wordbx.many{gap:3px;margin-top:4px}
.cv-wordbx.many i{width:19px;height:22px;border-width:1.5px;border-radius:4px}
.cv-wordbx.many i em{font-size:5.2px;top:0;left:2px}
.cv-whint{font-size:8px;color:var(--ink2);font-weight:700;text-align:center;margin-top:4px;line-height:1.25}
.cv-ex{display:flex;gap:8px;align-items:center}
.exsvg{width:100px;height:100px;flex:none;display:block}
.cv-exl{display:flex;flex-direction:column;gap:2px;min-width:0}
.cv-exl span{font-size:8px;font-weight:700;color:var(--ink2);line-height:1.2;white-space:nowrap}
.cv-exl span:last-child{color:var(--red);font-weight:800}
.cv-ck{list-style:none;display:flex;flex-direction:column;gap:2px}
.cv-ck li{font-size:8px;font-weight:700;color:var(--ink2);line-height:1.22;padding-left:12px;position:relative}
.cv-ck li:before{content:"☐";position:absolute;left:0;top:0;font-size:9px;color:var(--ink2)}
.ix{display:flex;align-items:center;gap:5px;min-height:0;font-size:10px;line-height:1.2}
.ixn{flex:none;width:17px;font-size:8.4px;font-weight:900;color:var(--ink2)}
.ixd{flex:none;width:6px;height:6px;border-radius:50%}
.ixname{flex:1;min-width:0;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ixmeta{flex:none;font-size:8px;font-weight:700;color:var(--ink2);white-space:nowrap}
.cv-note b{display:block;font-size:8.4px;letter-spacing:.12em;font-weight:900;color:var(--ink2);margin-bottom:2px}
.cv-note p{font-size:8.4px;line-height:1.28;color:var(--ink2);font-weight:600;margin-top:2px}
.cv-med{list-style:none;display:flex;gap:8px;flex-wrap:wrap;font-size:8.8px;font-weight:700}
.cv-leg{display:grid;grid-template-columns:1fr 1fr;gap:3px 6px}
.cv-leg span{font-size:7.8px;font-weight:700;color:var(--ink2);line-height:1.15}
.cv-vnote{border-top:1.5px dashed var(--red);padding-top:5px;font-size:8.4px;font-weight:700;color:var(--red);line-height:1.28}
.cv-bottom{display:flex;gap:8px;align-items:stretch;margin-top:2px}
.cv-owner{flex:1.25;display:flex;align-items:center;gap:10px;background:var(--card);border:2px solid var(--line);border-radius:10px;padding:5px 11px;min-width:0}
.cv-owner small{flex:none;font-size:8.5px;letter-spacing:.16em;font-weight:900;color:var(--ink2);text-transform:uppercase}
.cv-sign{flex:1;min-width:0;min-height:24px;border-bottom:2px dotted var(--ink2);font-size:16px;font-weight:800;line-height:1.25;padding:0 4px 1px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.cv-meta{flex:1;display:flex;flex-wrap:wrap;align-content:center;gap:3px 9px;border:2px solid var(--line);border-radius:10px;padding:5px 10px;font-size:8.4px;font-weight:700;color:var(--ink2);background:var(--card)}
.cv-meta b{color:var(--ink)}
.vwarn{border:3px double var(--red);border-radius:10px;padding:11px;text-align:center;margin-bottom:11px;background:var(--card)}
.vwarn h3{color:var(--red);font-size:17px;margin-bottom:4px}.vwarn p{font-size:11.5px;color:var(--ink2)}
.word{display:flex;gap:8px;justify-content:center;margin:12px 0;flex-wrap:wrap}
.word i{width:44px;height:50px;border:3px solid var(--line);border-radius:8px;background:var(--bg);display:flex;align-items:center;justify-content:center;font-size:20px;font-weight:900;font-style:normal;position:relative}
.word i em{position:absolute;top:2px;left:4px;font-style:normal;font-size:7px;font-weight:900;color:var(--ink2);line-height:1}
.vault.dense .word i em{font-size:5px;top:1px;left:2px}
.vault table td{padding:2px 3px}
.vault table td.wr{height:21px}
.vault .tblwrap{flex:1 1 0;min-height:0;display:flex;flex-direction:column;overflow:hidden}
.vault .tblwrap table{flex:1 1 auto}
.vault td.seal{font-size:16px;font-weight:900;color:var(--red)}
.vault .ktab{table-layout:fixed}
.vault .ktab td,.vault .ktab th{padding:1px 2px;font-size:8.6px}
.vault .ktab td{height:auto}
.vault .ktab td.mn{font-weight:900;text-align:left;padding-left:5px;white-space:nowrap}
.vault .ktab td.k{font-weight:900;background:var(--bg);color:var(--ink)}
.vault .ktab td.k0{color:var(--red);background:var(--card)}
.vault .ktab td.miss{color:var(--ink2);opacity:.3}
.vault .ktab td.kseal{font-weight:900;color:var(--red);background:var(--card)}
.vault .ktab .dot{display:inline-block;width:6px;height:6px;border-radius:50%;margin-right:3px;vertical-align:0}
.vault.dense table{font-size:7.6px;line-height:1.06}
.vault.dense th{font-size:6.4px;padding:1px 2px}
.vault.dense td{padding:0 2px}
.vault.dense .ktab td,.vault.dense .ktab th{font-size:6.7px;padding:0 1px;line-height:1.15}
.vault.dense .ktab .dot{width:4px;height:4px;margin-right:2px}
.vault.dense td.seal{font-size:10px}
.vault.dense table td.wr{height:8px}
.vault.dense .word{margin:4px 0;gap:5px}
.vault.dense .word i{width:28px;height:28px;font-size:13px;border-width:2px}
.vault.dense .vwarn{padding:4px 8px;margin-bottom:4px}
.vault.dense .vwarn h3{font-size:11.5px}
.vault.dense h3.sec{font-size:10.5px;margin:4px 0 2px;padding-bottom:1px}
.vault .vnote{font-size:9.5px;font-weight:700;color:var(--ink2);line-height:1.35;margin:4px 0 6px}
.vault.dense .vnote{font-size:7.4px;margin:2px 0 3px}
.vault .wordlbl{font-size:8px;font-weight:800;color:var(--ink2);text-align:center;margin-top:3px}
.frow{display:flex;gap:10px;align-items:flex-start;border:2px solid var(--line);border-radius:8px;padding:5px 10px;background:var(--card);margin-bottom:5px}
.frow b{width:150px;flex:none;font-size:11px;line-height:1.2}
.frow .fv{flex:1;min-width:0}
.frow .ff{display:block;font-size:13px;font-family:'Times New Roman',serif;line-height:1.25}
.frow .fe{display:block;font-size:9.5px;color:var(--ink2);font-weight:700;margin-top:1px;line-height:1.25}
.guide-note{font-size:10.5px;line-height:1.4;border-left:4px solid var(--amber);background:var(--card);padding:7px 11px;margin-top:8px;border-radius:0 8px 8px 0;font-weight:600}
.guide-note b{display:block;font-size:10.5px;letter-spacing:.08em;color:var(--red);margin-bottom:2px}
.cipher{display:grid;grid-template-columns:repeat(13,1fr);gap:3px;margin-top:6px}
.cipher span{border:1.2px solid var(--ink2);border-radius:4px;text-align:center;font-size:9px;font-weight:800;padding:2px;background:var(--card)}
.ddot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:6px;vertical-align:1px}
@media print{
 body{background:#fff}
 .page{margin:0;box-shadow:none;height:297mm;page-break-after:always;break-after:page}
 .page:last-of-type{page-break-after:auto;break-after:auto}
 .noprint,#agent-fab{display:none!important}
}
@page{size:SIZE;margin:0}
"""


def example_svg(th: dict) -> str:
    """Tiny worked 3x3 example map for the cover field-notes card."""
    cs, pad = 34, 9
    W = cs * 3 + 2 * pad
    f = lambda v: f"{v:.1f}"
    s = [f'<svg viewBox="0 0 {W} {W}" class="exsvg" xmlns="http://www.w3.org/2000/svg">']
    s.append(f'<rect x="1" y="1" width="{W-2}" height="{W-2}" rx="8" fill="{th["card"]}" stroke="{th["line"]}" stroke-width="2"/>')
    s.append(f'<rect x="{pad}" y="{pad}" width="{cs*3}" height="{cs*3}" fill="{th["grass"]}"/>')
    pts = " ".join(f"{pad + p[0]*cs + cs/2:.1f},{pad + p[1]*cs + cs/2:.1f}" for p in ((0, 2), (0, 1), (1, 1), (2, 1), (2, 2)))
    s.append(f'<polyline points="{pts}" fill="none" stroke="{th["card"]}" stroke-width="7" stroke-linecap="round" stroke-linejoin="round" opacity=".75"/>')
    s.append(f'<polyline points="{pts}" fill="none" stroke="{th["amber"]}" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round"/>')
    for i in range(4):
        s.append(f'<path d="M{pad+i*cs} {pad}V{pad+cs*3}M{pad} {pad+i*cs}H{pad+cs*3}" stroke="{th["line"]}" stroke-opacity=".3" stroke-width="1" fill="none"/>')
    for (x, y), v in {(0, 0): "41", (1, 0): "30", (2, 0): "66", (0, 1): "24", (1, 1): "12", (2, 1): "7", (1, 2): "55"}.items():
        s.append(f'<text x="{pad+x*cs+cs/2:.1f}" y="{pad+y*cs+cs*.64:.1f}" text-anchor="middle" font-size="15" font-weight="800" '
                 f'fill="{th["ink"]}" stroke="{th["card"]}" stroke-width="3" stroke-linejoin="round" paint-order="stroke">{v}</text>')
    X, Y = pad, pad + 2 * cs
    s.append(f'<rect x="{X}" y="{Y}" width="{cs}" height="{cs}" fill="{th["olive"]}" opacity=".32"/>')
    s.append(f'<rect x="{X+cs*.11:.1f}" y="{Y+cs*.44:.1f}" width="{cs*.78:.1f}" height="{cs*.34:.1f}" rx="{cs*.17:.1f}" fill="{th["olive"]}"/>')
    s.append(f'<text x="{X+cs/2:.1f}" y="{Y+cs*.68:.1f}" text-anchor="middle" font-size="8.6" font-weight="900" fill="{th["card"]}">YOU</text>')
    X, Y = pad + 2 * cs, pad + 2 * cs
    s.append(f'<rect x="{X}" y="{Y}" width="{cs}" height="{cs}" fill="{th["red"]}" opacity=".16"/>')
    s.append(f'<path d="M{X+cs*.36:.1f} {Y+cs*.45:.1f}V{Y+cs*.33:.1f}a{cs*.14:.1f} {cs*.14:.1f} 0 0 1 {cs*.28:.1f} 0V{Y+cs*.45:.1f}" '
             f'fill="none" stroke="{th["red"]}" stroke-width="{cs*.1:.1f}" stroke-linecap="round"/>')
    s.append(f'<rect x="{X+cs*.27:.1f}" y="{Y+cs*.42:.1f}" width="{cs*.46:.1f}" height="{cs*.34:.1f}" rx="{cs*.07:.1f}" fill="{th["red"]}"/>')
    s.append(f'<circle cx="{X+cs/2:.1f}" cy="{Y+cs*.56:.1f}" r="{cs*.05:.1f}" fill="{th["card"]}"/>')
    s.append(f'<rect x="{X+cs*.485:.1f}" y="{Y+cs*.58:.1f}" width="{cs*.03:.1f}" height="{cs*.08:.1f}" fill="{th["card"]}"/>')
    s.append("</svg>")
    return "".join(s)


def to_html(book: dict, preview=False) -> str:
    th = THEMES.get(book.get("theme", "light"), THEMES["light"])
    t = _t(book)
    lang = book.get("lang", "en")
    size = "A4" if book.get("page_size", "A4") == "A4" else "letter"
    css = CSS.replace("SIZE", size)
    vars_ = "".join(f"--{k}:{v};" for k, v in th.items())
    uic = _uic(book)
    out = [f"<!DOCTYPE html><html lang='{lang}'><head><meta charset='utf-8'>",
           f"<meta name='viewport' content='width=device-width,initial-scale=1'>",
           f"<title>{html.escape(book['title'])}</title>",
           f"<meta name='book-uic' content='{html.escape(str(book.get('uic', '')))}'>",
           f"<style>:root{{{vars_}}}{css}</style></head><body>"]
    if preview:
        out.append("<div class='noprint' style='position:sticky;top:0;z-index:9;background:#12180e;color:#e9ddc2;"
                   "padding:10px 16px;font:700 13px system-ui;display:flex;gap:12px;align-items:center'>"
                   "<span>📖 " + html.escape(book["title"]) + "</span>"
                   + f"<span style='opacity:.7'>{book['pages']} pages · UIC {uic}</span>"
                   "<button onclick='window.print()' style='margin-left:auto;background:#f0a91f;border:0;"
                   "padding:8px 16px;border-radius:8px;font-weight:800;cursor:pointer'>🖨 Print / PDF</button></div>")

    levels = [d for d in ("easy", "medium", "hard") if book["counts"].get(d)]
    dcol = {"easy": "var(--olive)", "medium": "var(--amber)", "hard": "var(--red)"}
    order = [m for d in levels for m in book["missions"] if m["difficulty"] == d]

    # ---- stylish cover: brand + UIC, hero title, chain example, how-to, mission index, notes
    step_cards = "".join(
        f"<div class='cv-step'><span class='cv-n'>{i+1}</span><div><b>{t['s'+str(i+1)]}</b>"
        f"<p>{t['s'+str(i+1)+'d']}</p></div></div>" for i in range(4))
    nmiss = len(order)
    ix_cols = 2 if nmiss > 12 else 1
    ix_rows = max(1, (nmiss + ix_cols - 1) // ix_cols)
    ix_style = f"grid-template-rows:repeat({ix_rows},minmax(0,1fr));max-height:{ix_rows * 44}px"
    ticks = "" if ix_cols == 2 else "<span class='ixm'><i class='g'></i><i class='s'></i><i class='b'></i></span>"
    ix_items = "".join(
        f"<div class='ix'><span class='ixn'>{m['no']}</span>"
        f"<span class='ixd' style='background:{dcol[m['difficulty']]}'></span>"
        f"<span class='ixname'>{html.escape(_name(m, lang))}</span>"
        f"<span class='ixmeta'>{m['n']}×{m['n']} · ≤{m['limit']}</span>{ticks}</div>"
        for m in order)
    word_boxes = "".join(f"<i><em>{m['no']}</em></i>" for m in order)
    word_cls = " many" if nmiss > 24 else ""
    ex_lines = "".join(f"<span>{html.escape(x)}</span>" for x in t["ex"])
    ck_items = "".join(f"<li>{html.escape(x)}</li>" for x in t["ck"])
    leg_keys = (("forest", "🌲"), ("mtn", "⛰️"), ("river", "🌊"), ("bridge", "🌉"),
                ("wall", "🧱"), ("sight", "👁️"), ("vaultc", "🔒"))
    leg_items = "".join(f"<span>{ic} {t[k]}</span>" for k, ic in leg_keys)
    cnt_txt = " · ".join(f"{t['levels'][d]} {book['counts'][d]}" for d in ("easy", "medium", "hard"))
    owner = html.escape(book.get("owner", "") or "")
    out.append(
        f"<section class='page cover'>"
        f"<div class='cv-top'>"
        f"<div class='cv-brand'><span class='cv-badge'>CK</span><div><b>CHAIN BOOK FORGE</b>"
        f"<span>★ CHAIN KEY ★ · {t['pencil']}</span></div></div>"
        f"<div class='cv-uic'><small>{t['uic']}</small><b>{uic}</b></div></div>"
        f"<div class='cv-hero'><div class='cv-kicker'>★ CHAIN KEY WAR BOOK ★</div>"
        f"<h1>{html.escape(book['title'])}</h1>"
        f"<div class='cv-rule'><i></i><span>◆</span></div>"
        f"<p class='cv-sub'>{html.escape(book['subtitle'])}</p></div>"
        f"<div class='cv-chain'><span class='cv-chip'>K₀ = 2 + 5 = <b>7</b></span><em>→</em>"
        f"<span class='cv-chip'>K₁ = 7 × 2 = <b>14</b></span><em>→</em>"
        f"<span class='cv-chip'>K₂ = 14 − 6 = <b>8</b></span><em>→</em>"
        f"<span class='cv-chip lock'>🔒 {t['vault']}</span></div>"
        f"<div class='cv-how'><div class='cv-h'><span class='cv-hlabel'>{t['howto']}</span></div>"
        f"<div class='cv-steps'>{step_cards}</div></div>"
        f"<div class='cv-mid'>"
        f"<div class='cv-card cv-index'><div class='cv-h'><span class='cv-hlabel'>{t['inside']}</span>"
        f"<span class='cv-cnt'>{nmiss} {t['mcnt']} · {cnt_txt}</span></div>"
        f"<div class='cv-ix{' two' if ix_cols == 2 else ''}' style='{ix_style}'>{ix_items}</div>"
        f"<div class='cv-word'><div class='cv-h'><span class='cv-hlabel'>{t['code']}</span></div>"
        f"<div class='cv-wordbx{word_cls}'>{word_boxes}</div>"
        f"<p class='cv-whint'>{t['wordhint']}</p></div></div>"
        f"<div class='cv-card cv-notes'><div class='cv-h'><span class='cv-hlabel'>{t['fieldnotes']}</span></div>"
        f"<div class='cv-note'><b>{t['score']}</b><ul class='cv-med'>"
        f"<li>🥇 {t['gold']} ★★★</li><li>🥈 {t['silver']} ★★</li><li>🥉 {t['bronze']} ★</li></ul></div>"
        f"<div class='cv-note'><b>{t['legend']}</b><div class='cv-leg'>{leg_items}</div></div>"
        f"<div class='cv-note'><b>{t['example']}</b><div class='cv-ex'>{example_svg(th)}"
        f"<div class='cv-exl'>{ex_lines}</div></div></div>"
        f"<div class='cv-note'><b>⚠ {t['chainhow']}</b><p>{t['chainexp']}</p></div>"
        f"<div class='cv-note'><b>{t['check']}</b><ul class='cv-ck'>{ck_items}</ul></div>"
        f"<div class='cv-vnote'>{t['vaultnote']}</div></div></div>"
        f"<div class='cv-bottom'>"
        f"<div class='cv-owner'><small>{t['commander']}</small><div class='cv-sign'>{owner}</div></div>"
        f"<div class='cv-meta'><span>Seed <b>{book['seed']}</b></span>"
        f"<span><b>{len(book['missions'])}</b> {t['mission']}</span>"
        f"<span><b>{book['pages']}</b> {t['page']}</span>"
        f"<span>Easy <b>{book['counts']['easy']}</b> · Medium <b>{book['counts']['medium']}</b> · Hard <b>{book['counts']['hard']}</b></span>"
        f"</div></div>"
        f"<div class='pf'><span>CHAIN BOOK FORGE · UIC {uic}</span>"
        f"<span>{t['page']} 1 {t['of']} {book['pages']}</span></div></section>")

    # ---- mission sheets: two games per A4 page (cut apart), easy → medium → hard
    def _slot(m, pageno):
        n_ops = max(1, len(m["ops"]))
        row_h = max(22, min(44, 256 // n_ops))
        rows = "".join(
            f"<tr><td>{j+1}</td><td class='rule'>K{j} {op['label']}</td><td class='wr' style='height:{row_h}px'></td></tr>"
            for j, op in enumerate(m["ops"]))
        hint = _hint(m, lang)
        hint_html = f"<span class='ghint'>💡 {html.escape(hint)}</span>" if hint else ""
        return (
            f"<div class='mslot'>"
            f"<div class='mph'><span class='mkick'><span class='ddot' style='background:{dcol[m['difficulty']]}'></span>{m['difficulty'].upper()}</span>"
            f"<span class='mtitle'>{t['mission']} {m['no']} — {html.escape(_name(m, lang))}</span>"
            f"<span class='mmeta'>{m['n']}×{m['n']} · {len(m['keys'])} {t['links']}</span></div>"
            f"<div class='mbrief'>{m['brief']}</div>"
            f"<div class='mrow'>"
            f"<div class='mmap'>{map_svg(m, th, 60)}</div>"
            f"<div class='mcol'>"
            f"<div class='mgate'><div class='gt'><small>{t['gate']} · {m['base']['topic_' + lang]}</small>"
            f"<p>K₀: {html.escape(_q(m, lang))}</p>{hint_html}</div><div class='abox'>K₀<br>___</div></div>"
            f"<table><colgroup><col style='width:15%'><col style='width:47%'><col style='width:38%'></colgroup>"
            f"<thead><tr><th>{t['step']}</th><th>{t['rule']}</th><th>{t['key']}</th></tr></thead><tbody>{rows}</tbody></table>"
            f"<div class='warn'>{t['warn']}</div>"
            f"<div class='msteps'><b>{t['steps']} (≤ {m['limit']}):</b><div class='track'>{'<i></i>' * m['limit']}</div></div>"
            f"<ul class='mmed'><li>🥇 {t['gold']} ★3 : ≤{m['gold']}</li>"
            f"<li>🥈 {t['silver']} ★2 : ≤{m['silver']}</li>"
            f"<li>🥉 {t['bronze']} ★1</li></ul>"
            f"<div class='mres'><span>🏁 <b>{t['result']}</b></span><span>{t['rfoot']}</span></div>"
            f"</div></div>"
            f"<div class='mpf'><span>CHAIN KEY · {t['mission']} {m['no']} · UIC {uic}</span>"
            f"<span>{t['page']} {pageno} {t['of']} {book['pages']}</span></div></div>"
        )

    pageno = 1
    for i in range(0, len(order), 2):
        pageno += 1
        pair = order[i:i + 2]
        body = _slot(pair[0], pageno)
        if len(pair) == 2:
            body += "<div class='cut'><span>✂ CUT HERE</span></div>" + _slot(pair[1], pageno)
        out.append(f"<section class='page sheet'>{body}</section>")

    out.append("</body></html>")
    return "".join(out)


def vault_html(book: dict, preview: bool = False) -> str:
    """Standalone Key Book / Vault (verification) page — never included in the book exports.

    Works from the compact key book stored in the database: every mission only needs
    ``no``, ``difficulty``, ``seal``, ``letter_offset``, ``letter_value``, ``letter`` and
    ``keys`` (K₀ … Kₙ).  All keys are listed in one organised table, followed by the
    seal check, the letter check and the secret-word boxes.
    """
    th = THEMES.get(book.get("theme", "light"), THEMES["light"])
    t = _t(book)
    lang = book.get("lang", "en")
    size = "A4" if book.get("page_size", "A4") == "A4" else "letter"
    css = CSS.replace("SIZE", size)
    vars_ = "".join(f"--{k}:{v};" for k, v in th.items())
    uic = _uic(book)
    missions = sorted(book.get("missions", []), key=lambda m: (m.get("idx", 0), m.get("no", "")))
    nm = len(missions)
    maxk = max([len(m.get("keys", [])) for m in missions] or [1])
    one = nm <= 6
    three = nm > 24
    two = (not one) and (not three)
    npages = 1 if one else (2 if two else 3)
    dense = " dense" if nm > 12 else ""
    dcol = {"easy": "var(--olive)", "medium": "var(--amber)", "hard": "var(--red)"}
    out = [f"<!DOCTYPE html><html lang='{lang}'><head><meta charset='utf-8'>",
           f"<meta name='viewport' content='width=device-width,initial-scale=1'>",
           f"<title>🔒 {t['vault']} — {html.escape(book['title'])}</title>",
           f"<style>:root{{{vars_}}}{css}</style></head><body>"]
    if preview:
        out.append("<div class='noprint' style='position:sticky;top:0;z-index:9;background:#3a1410;color:#ffe3c2;"
                   "padding:10px 16px;font:700 13px system-ui;display:flex;gap:12px;align-items:center'>"
                   f"<span>🔒 {t['vault']} · UIC {uic}</span>"
                   f"<span style='opacity:.8'>{nm} {t['mission']} · {npages} {t['page']}</span>"
                   "<button onclick='window.print()' style='margin-left:auto;background:#f0a91f;border:0;"
                   "padding:8px 16px;border-radius:8px;font-weight:800;cursor:pointer'>🖨 Print / PDF</button></div>")

    def _sub(i: int) -> str:
        return "".join("₀₁₂₃₄₅₆₇₈₉"[int(d)] for d in str(i))

    # ---- ALL KEYS table: K0 .. Kn for every mission, organised by mission number
    kheads = "".join(f"<th>K{_sub(i)}</th>" for i in range(maxk))
    kcol = f"{80 / maxk:g}" if maxk else "80"
    kwidths = "".join(f"<col style='width:{kcol}%'>" for _ in range(maxk))
    krows = []
    for m in missions:
        keys = m.get("keys") or []
        cells = []
        for i in range(maxk):
            if i < len(keys):
                cells.append(f"<td class='k{' k0' if i == 0 else ''}'>{keys[i]}</td>")
            else:
                cells.append("<td class='miss'>·</td>")
        krows.append(
            f"<tr><td class='mn'><span class='dot' style='background:{dcol.get(m.get('difficulty'), 'var(--ink2)')}'></span>"
            f"{t['mission']} {m.get('no', '')}</td>{''.join(cells)}"
            f"<td class='kseal'>{m.get('seal', '')}</td></tr>")
    keys_sec = (f"<h3 class='sec'>{t['allkeys']}</h3><p class='vnote'>{t['keybooknote']}</p>"
                f"<table class='ktab'><colgroup><col style='width:12%'>{kwidths}<col style='width:8%'></colgroup>"
                f"<thead><tr><th>{t['mission']}</th>{kheads}<th>{t['seal']}</th></tr></thead>"
                f"<tbody>{''.join(krows)}</tbody></table>")

    # ---- SEAL CHECK: player's sum vs true seal
    vr = "".join(f"<tr><td><b>{t['mission']} {m['no']}</b></td><td class='wr'></td>"
                 f"<td class='seal'>{m['seal']}</td><td class='wr'>☐</td></tr>"
                 for m in missions)
    seal_sec = (f"<h3 class='sec'>{t['seal']}</h3>"
                f"<div class='tblwrap'><table><thead><tr><th>{t['mission']}</th><th>{t['yoursum']}</th>"
                f"<th>{t['seal']}</th><th>{t['match']}</th></tr></thead><tbody>{vr}</tbody></table></div>")

    # ---- LETTER CHECK: last key − offset = value → letter
    lr = []
    for m in missions:
        keys = m.get("keys") or []
        last = keys[-1] if keys else m.get("last", "")
        lr.append(f"<tr><td><b>{t['mission']} {m['no']}</b></td><td><b>{last}</b></td>"
                  f"<td>− {m['letter_offset']}</td><td><b>{m['letter_value']}</b></td>"
                  f"<td class='seal'>{m['letter']}</td></tr>")
    letter_sec = (f"<h3 class='sec'>{t['letter']}</h3>"
                  f"<div class='tblwrap'><table><thead><tr><th>{t['mission']}</th><th>{t['lastkey']}</th>"
                  f"<th>{t['subtract']}</th><th>=</th><th>{t['letter']}</th></tr></thead>"
                  f"<tbody>{''.join(lr)}</tbody></table></div>")

    # ---- SECRET WORD boxes (one per mission) + purpose explanation
    nword = len(book.get("code") or "") or nm
    word_boxes = "".join(f"<i><em>{i + 1:02d}</em></i>" for i in range(nword))
    word_sec = (f"<h3 class='sec'>{t['code']}</h3><div class='word'>{word_boxes}</div>"
                f"<p class='vnote' style='text-align:center'>{t['secretuse']}</p>")

    def _head():
        return (f"<div class='ph'><div><div class='kick'>VERIFY HERE ONLY · KEY BOOK · UIC {uic}</div>"
                f"<h2>🔒 {t['vault']}</h2></div>"
                f"<div style='text-align:right;font-size:9px;font-weight:800;color:var(--ink2);letter-spacing:.06em'>"
                f"{html.escape(book['title'])}<br>UIC {uic}</div></div>"
                f"<div class='vwarn'><h3>⛔ {t['nosecret']}</h3></div>")

    def _foot(pno):
        return (f"<div class='pf'><span>CHAIN KEY · {t['keybook']} · UIC {uic}</span>"
                f"<span>{t['page']} {pno} {t['of']} {npages}</span></div>")

    pages = []
    if one:
        pages = [keys_sec + seal_sec + letter_sec + word_sec]
    elif two:
        pages = [keys_sec + seal_sec, letter_sec + word_sec]
    else:
        pages = [keys_sec, seal_sec, letter_sec + word_sec]
    for i, body in enumerate(pages, 1):
        out.append(f"<section class='page vault{dense}'>{_head()}{body}{_foot(i)}</section>")
    out.append("</body></html>")
    return "".join(out)


# --------------------------------------------------------------------------- #
#  Markdown
# --------------------------------------------------------------------------- #
def to_markdown(book: dict) -> str:
    t = _t(book)
    lang = book.get("lang", "en")
    o = [f"# {book['title']}", f"> {book['subtitle']}  ",
         f"> UIC `{_uic(book)}` · Seed `{book['seed']}` · {book['pages']} pages · "
         f"Easy {book['counts']['easy']} / Medium {book['counts']['medium']} / Hard {book['counts']['hard']}",
         "",
         f"> {t['chainexp']}",
         f"> {t['warn']}",
         f"> Guide (rules + formulas): download the separate Guide PDF/HTML.",
         f"> {t['vaultnote']}",
         "", "---", ""]
    levels = [d for d in ("easy", "medium", "hard") if book["counts"].get(d)]
    for level in levels:
        group = [m for m in book["missions"] if m["difficulty"] == level]
        o.append(f"### {t['levels'][level]} — {len(group)}")
        for m in group:
            o += [f"## {t['mission']} {m['no']} — {_name(m,lang)}",
                  f"`{m['difficulty']}` · {m['n']}×{m['n']} · {len(m['keys'])} links · ≤ {m['limit']} steps", "",
                  m["brief"], "",
                  f"**{t['gate']}** ({m['base']['topic_'+lang]}): `{_q(m,lang)}` → K₀ = `____`", "",
                  f"| {t['step']} | {t['rule']} | {t['key']} |",
                  "|---|---|---|"]
            for j, op in enumerate(m["ops"]):
                o.append(f"| {j+1} | `K{j} {op['label']}` | ____ |")
            o += ["", "```"]
            cells = {(c["x"], c["y"]): c for c in m["cells"]}
            head = "    " + " ".join(f"{'ABCDEFGH'[x]:>3}" for x in range(m["n"]))
            o.append(head)
            for y in range(m["n"]):
                row = [f"{y+1:>2} "]
                for x in range(m["n"]):
                    c = cells[(x, y)]
                    if (x, y) == tuple(m["start"]):
                        row.append("  @ ")
                    elif (x, y) == tuple(m["vault"]):
                        row.append("  V ")
                    elif c["terrain"] == "mtn":
                        row.append("  ^ ")
                    elif c["terrain"] == "river":
                        row.append("  ~ ")
                    elif c["terrain"] == "bridge":
                        row.append("  = ")
                    elif c["terrain"] == "wall":
                        row.append("  # ")
                    elif c["terrain"] == "guard":
                        row.append("  G ")
                    elif c["terrain"] == "forest":
                        row.append(f"{c['num']:>3}*")
                    else:
                        row.append(f"{c['num']:>3}{'!' if c['sight'] else ' '}")
                o.append("".join(row))
            o += ["```", "", "`@`=you `V`=vault `^`=mountain `~`=river `=`=bridge `#`=wall "
                  "`G`=guard `*`=forest `!`=guard sight", "", "---", ""]
    o += [f"> {t['vaultnote']}"]
    return "\n".join(o)


_SECRET_MISSION_KEYS = ("keys", "path", "seal", "last", "letter_offset", "letter_value",
                        "letter", "validation")


def public_book(book: dict) -> dict:
    """Copy of the book that is safe to hand to players: every answer-bearing field
    (key chain, solution path, seal, letter data, gate answer, secret word) is removed.
    The Vault stays server-side and is fetched separately with the book's UIC."""
    out = {k: v for k, v in book.items() if k != "code"}
    ms = []
    for m in book.get("missions", []):
        mm = {k: v for k, v in m.items() if k not in _SECRET_MISSION_KEYS}
        if isinstance(mm.get("base"), dict):
            mm["base"] = {k: v for k, v in mm["base"].items() if k != "a"}
        ms.append(mm)
    out["missions"] = ms
    out["answers_withheld"] = True
    return out


def to_json(book: dict, redact: bool = True) -> str:
    """JSON export (indent 2). Redacted by default: no keys, path, seal, letter, gate
    answer or secret code, so the Vault never leaves the server. Pass ``redact=False``
    only for internal/debug raw dumps (never served to players)."""
    data = public_book(book) if redact else book
    return json.dumps(data, ensure_ascii=False, indent=2)


# --------------------------------------------------------------------------- #
#  PDF
# --------------------------------------------------------------------------- #
def _find_chromium() -> str:
    """Locate a Chromium/Chrome executable usable by Playwright ('' if none)."""
    env = os.environ.get("CHAINBOOK_CHROMIUM", "").strip()
    if env and os.path.exists(env):
        return env
    bases = []
    if os.environ.get("PLAYWRIGHT_BROWSERS_PATH"):
        bases.append(os.environ["PLAYWRIGHT_BROWSERS_PATH"])
    local = os.environ.get("LOCALAPPDATA", "")
    if local:
        bases.append(os.path.join(local, "ms-playwright"))
    home = os.path.expanduser("~")
    bases += [os.path.join(home, ".cache", "ms-playwright"),
              os.path.join(home, "Library", "Caches", "ms-playwright")]
    rels = (
        os.path.join("chrome-win64", "chrome.exe"),
        os.path.join("chrome-win", "chrome.exe"),
        os.path.join("chrome-linux64", "chrome"),
        os.path.join("chrome-linux", "chrome"),
        "chrome",
        os.path.join("chrome-mac", "Chromium.app", "Contents", "MacOS", "Chromium"),
        os.path.join("chrome-headless-shell-win64", "chrome-headless-shell.exe"),
        os.path.join("chrome-headless-shell-linux64", "chrome-headless-shell"),
    )
    for base in bases:
        if not os.path.isdir(base):
            continue
        try:
            entries = sorted(os.listdir(base), reverse=True)
        except OSError:
            continue
        for name in entries:
            if name.startswith("chromium-") or name.startswith("chromium_headless_shell-"):
                for rel in rels:
                    p = os.path.join(base, name, rel)
                    if os.path.exists(p):
                        return p
    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        "/usr/bin/chromium", "/usr/bin/chromium-browser", "/usr/bin/google-chrome",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
    ]
    for p in candidates:
        if os.path.exists(p):
            return p
    return ""


def playwright_ready() -> bool:
    """True when the Playwright package and a Chromium binary are both available."""
    try:
        import playwright  # noqa: F401
    except Exception:                                      # noqa: BLE001
        return False
    return bool(_find_chromium())


def _playwright_pdf(html_text: str) -> bytes:
    """Render self-contained HTML to PDF with headless Chromium (via Playwright)."""
    from playwright.sync_api import sync_playwright
    exe = _find_chromium()
    with sync_playwright() as p:
        kw = {"headless": True, "args": ["--disable-gpu", "--no-sandbox"]}
        if exe:
            norm = os.path.normcase(os.path.abspath(exe))
            chrome_sys = {os.path.normcase(os.path.abspath(q)) for q in (
                r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe")}
            edge_sys = {os.path.normcase(os.path.abspath(q)) for q in (
                r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                r"C:\Program Files\Microsoft\Edge\Application\msedge.exe")}
            if norm in chrome_sys and not os.environ.get("CHAINBOOK_CHROMIUM"):
                kw["channel"] = "chrome"
            elif norm in edge_sys and not os.environ.get("CHAINBOOK_CHROMIUM"):
                kw["channel"] = "msedge"
            else:
                kw["executable_path"] = exe
        browser = p.chromium.launch(**kw)
        try:
            page = browser.new_page()
            page.set_content(html_text, wait_until="load")
            return page.pdf(print_background=True, prefer_css_page_size=True,
                            format="A4", margin={"top": "0", "bottom": "0",
                                                 "left": "0", "right": "0"})
        finally:
            browser.close()


def pdf_engine() -> str:
    try:
        import playwright  # noqa: F401
        if _find_chromium():
            return "playwright"
    except Exception:                                      # noqa: BLE001
        pass
    try:
        import weasyprint  # noqa: F401
        return "weasyprint"
    except Exception:                                      # noqa: BLE001
        pass
    try:
        import reportlab  # noqa: F401
        return "reportlab"
    except Exception:                                      # noqa: BLE001
        return "none"


def guide_html(lang: str = "en", theme: str = "light") -> str:
    th = THEMES.get(theme, THEMES["light"])
    t = L["ta" if lang == "ta" else "en"]
    vars_ = "".join(f"--{k}:{v};" for k, v in th.items())
    css = CSS.replace("SIZE", "A4")
    out = [f"<!DOCTYPE html><html lang='{lang}'><head><meta charset='utf-8'>",
           f"<meta name='viewport' content='width=device-width,initial-scale=1'>",
           f"<title>Chain Key Guide</title>",
           f"<style>:root{{{vars_}}}{css}</style></head><body>"]
    # Rules page
    out.append(f"<section class='page'><div class='ph'><div><div class='kick'>FIELD MANUAL</div>"
               f"<h2>{t['rules']}</h2></div></div>"
               f"<h3 class='sec'>{t['chainhow']}</h3>"
               f"<div class='brief'>{t['chainexp']}</div>"
               f"<div class='cards'>"
               + "".join(f"<div class='card'><span class='n'>{i+1}</span><b>{t['s'+str(i+1)]}</b><p>{t['s'+str(i+1)+'d']}</p></div>"
                         for i in range(4))
               + f"</div><div class='guide-note'><b>🎓 GRADE 9</b>{t['grade9note']}</div>"
               f"<h3 class='sec'>{t['legend']}</h3><div class='leg'>"
               + "".join(f"<span>{t[k]}</span>" for k in ("forest", "mtn", "river", "bridge", "wall", "sight", "vaultc"))
               + f"</div><div class='guide-note'><b>🔑 {t['code']}</b>{t['secretuse']}</div>"
               f"<div class='warn'>{t['warn']}</div>"
               f"<div class='pf'><span>CHAIN KEY GUIDE</span><span>{t['page']} 1 {t['of']} 2</span></div></section>")
    # Formula page
    frows = "".join(
        f"<div class='frow'><b>{_formula_name(f, lang)}</b><div class='fv'>"
        f"<span class='ff'>{_formula_text(f, lang)}</span>"
        f"<span class='fe'>{_formula_ex(f, lang)}</span></div></div>"
        for f in FORMULAS)
    out.append(f"<section class='page'><div class='ph'><div><div class='kick'>GRADE 9 · GATE HINTS</div>"
               f"<h2>{t['formula']}</h2></div></div>"
               f"<p class='guide-note' style='margin-top:0;margin-bottom:7px'>{t['formulanote']}</p>"
               + frows
               + "<h3 class='sec'>A=1 … Z=26</h3><div class='cipher'>"
               + "".join(f"<span>{chr(65+i)}<br>{i+1}</span>" for i in range(26))
               + f"</div><div class='pf'><span>CHAIN KEY GUIDE</span><span>{t['page']} 2 {t['of']} 2</span></div></section>")
    out.append("</body></html>")
    return "".join(out)


def to_pdf(book: dict, engine: str = "auto") -> bytes:
    eng = pdf_engine() if engine == "auto" else engine
    if eng == "playwright":
        return _playwright_pdf(to_html(book))
    if eng == "weasyprint":
        from weasyprint import HTML
        return HTML(string=to_html(book), base_url=".").write_pdf()
    if eng == "reportlab":
        return _reportlab_pdf(book)
    raise RuntimeError("No PDF engine. Install reportlab (pip), or playwright + chromium (pip install playwright && playwright install chromium).")


def guide_pdf(lang: str = "en", theme: str = "light", engine: str = "auto") -> bytes:
    eng = pdf_engine() if engine == "auto" else engine
    if eng == "playwright":
        return _playwright_pdf(guide_html(lang, theme))
    if eng == "weasyprint":
        from weasyprint import HTML
        return HTML(string=guide_html(lang, theme), base_url=".").write_pdf()
    # ReportLab standalone guide
    if eng == "reportlab":
        return _reportlab_guide_pdf(lang, theme)
    raise RuntimeError("Guide PDF requires Playwright, WeasyPrint or ReportLab.")


def vault_pdf(book: dict, engine: str = "auto") -> bytes:
    eng = pdf_engine() if engine == "auto" else engine
    if eng == "playwright":
        return _playwright_pdf(vault_html(book))
    if eng == "weasyprint":
        from weasyprint import HTML
        return HTML(string=vault_html(book), base_url=".").write_pdf()
    if eng == "reportlab":
        return _reportlab_vault_pdf(book)
    raise RuntimeError("Vault PDF requires Playwright, WeasyPrint or ReportLab.")


def _reportlab_guide_pdf(lang: str, theme: str) -> bytes:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    from reportlab.lib.colors import HexColor
    import io
    th = THEMES.get(theme, THEMES["light"])
    t = L["ta" if lang == "ta" else "en"]
    W, H = A4
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    INK, INK2, RED = HexColor(th["ink"]), HexColor(th["ink2"]), HexColor(th["red"])
    M = 16 * 2.83465  # 16mm

    def page_bg():
        c.setFillColor(HexColor(th["bg"])); c.rect(0, 0, W, H, stroke=0, fill=1)

    def header(kick, title, pno):
        c.setFillColor(RED); c.setFont("Helvetica-Bold", 8); c.drawString(M, H - M, _ascii(kick))
        c.setFillColor(INK); c.setFont("Helvetica-Bold", 19); c.drawString(M, H - M - 20, _ascii(title))
        c.setStrokeColor(INK); c.setLineWidth(2.4); c.line(M, H - M - 28, W - M, H - M - 28)
        c.setStrokeColor(INK2); c.setLineWidth(1); c.line(M, M - 6, W - M, M - 6)
        c.setFont("Helvetica-Bold", 7.5); c.setFillColor(INK2)
        c.drawString(M, M - 16, "CHAIN KEY GUIDE"); c.drawRightString(W - M, M - 16, f"Page {pno} / 2")

    def box(x, y, w, h, fill=HexColor(th["card"]), stroke=INK, lw=1.6):
        c.setFillColor(fill); c.setStrokeColor(stroke); c.setLineWidth(lw); c.roundRect(x, y, w, h, 6, 1, 1)

    # Page 1: Rules
    page_bg(); header("FIELD MANUAL", t["rules"], 1)
    y = H - M - 55
    c.setFont("Helvetica-Bold", 12); c.setFillColor(INK); c.drawString(M, y, _ascii(t["chainhow"])); y -= 20
    c.setFont("Helvetica", 11); c.setFillColor(INK2)
    words = _ascii(t["chainexp"]).split()
    line = ""
    for w_ in words:
        if c.stringWidth(line + " " + w_, "Helvetica", 11) > W - 2 * M:
            c.drawString(M, y, line); y -= 16; line = w_
        else: line = (line + " " + w_).strip()
    c.drawString(M, y, line); y -= 35
    cw = (W - 2 * M - 30) / 4
    for i in range(4):
        x = M + i * (cw + 10)
        box(x, y - 80, cw, 80)
        c.setFillColor(RED); c.setFont("Helvetica-Bold", 9); c.drawString(x + 6, y - 18, _ascii(t["s" + str(i + 1)]))
        c.setFillColor(INK2); c.setFont("Helvetica", 8)
        txt = _ascii(t["s" + str(i + 1) + "d"])
        line, yy = "", y - 32
        for w_ in txt.split():
            if c.stringWidth(line + " " + w_, "Helvetica", 8) > cw - 12:
                c.drawString(x + 6, yy, line); yy -= 10; line = w_
            else: line = (line + " " + w_).strip()
        c.drawString(x + 6, yy, line)
    y -= 110; c.setFillColor(INK); c.setFont("Helvetica-Bold", 12); c.drawString(M, y, _ascii(t["legend"])); y -= 20
    c.setFont("Helvetica", 9.5); c.setFillColor(INK2)
    for k in ("forest", "mtn", "river", "bridge", "wall", "sight", "vaultc"):
        c.drawString(M, y, "- " + _ascii(t[k])); y -= 14
    y -= 10
    c.setFillColor(RED); c.setFont("Helvetica-Bold", 11); c.drawString(M, y, "SECRET WORD"); y -= 16
    c.setFillColor(INK2); c.setFont("Helvetica", 9.5)
    line = ""
    for w_ in _ascii(t["secretuse"]).split():
        test = (line + " " + w_).strip()
        if c.stringWidth(test, "Helvetica", 9.5) > W - 2 * M:
            c.drawString(M, y, line); y -= 13; line = w_
        else:
            line = test
    if line:
        c.drawString(M, y, line)
    y -= 24
    c.setFillColor(INK2); c.setFont("Helvetica", 9)
    line = ""
    for w_ in _ascii(t["grade9note"]).split():
        test = (line + " " + w_).strip()
        if c.stringWidth(test, "Helvetica", 9) > W - 2 * M:
            c.drawString(M, y, line); y -= 12; line = w_
        else:
            line = test
    if line:
        c.drawString(M, y, line)
    c.showPage()

    # Page 2: Formulas
    page_bg(); header("GRADE 9 · GATE HINTS", t["formula"], 2)
    y = H - M - 55
    for f in FORMULAS:
        box(M, y - 34, W - 2 * M, 34)
        c.setFillColor(INK); c.setFont("Helvetica-Bold", 9.5)
        c.drawString(M + 10, y - 14, _ascii(_formula_name(f, lang)))
        c.setFont("Helvetica", 11)
        c.drawString(M + 150, y - 14, _ascii(_formula_text(f, lang)))
        c.setFillColor(INK2); c.setFont("Helvetica", 7.6)
        c.drawString(M + 150, y - 27, _ascii(_formula_ex(f, lang)))
        y -= 40
    y -= 8; c.setFont("Helvetica-Bold", 12); c.setFillColor(INK); c.drawString(M, y, "CIPHER A=1 ... Z=26"); y -= 20
    for i in range(26):
        x = M + (i % 13) * ((W - 2 * M) / 13); yy = y - (i // 13) * 22
        box(x, yy - 18, (W - 2 * M) / 13 - 3, 18, lw=1)
        c.setFillColor(RED); c.setFont("Helvetica-Bold", 9); c.drawCentredString(x + ((W - 2 * M) / 13 - 3) / 2, yy - 8, chr(65 + i))
        c.setFillColor(INK2); c.setFont("Helvetica", 7); c.drawCentredString(x + ((W - 2 * M) / 13 - 3) / 2, yy - 15, str(i + 1))
    c.showPage(); c.save()
    return buf.getvalue()


def _ascii(s: str) -> str:
    rep = {"²": "^2", "³": "^3", "×": "x", "÷": "/", "−": "-", "–": "-", "—": "-",
           "π": "pi", "🔒": "[LOCK]", "★": "*", "⛔": "!", "🥇": "G", "🥈": "S",
           "🥉": "B", "🎖": "*", "☐": "[ ]", "→": "->", "≤": "<=", "…": "..."}
    for a, b in rep.items():
        s = s.replace(a, b)
    return "".join(ch if 32 <= ord(ch) < 127 else "?" if ord(ch) > 127 else ch for ch in s)


def _reportlab_pdf(book: dict) -> bytes:
    from reportlab.lib.pagesizes import A4, letter
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas
    from reportlab.lib.colors import HexColor, Color
    from reportlab.pdfbase.pdfmetrics import stringWidth

    th = THEMES.get(book.get("theme", "light"), THEMES["light"])
    if book.get("theme") == "dark":
        th = THEMES["light"]
    size = A4 if book.get("page_size", "A4") == "A4" else letter
    W, H = size
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=size)
    INK, INK2 = HexColor(th["ink"]), HexColor(th["ink2"])
    RED, AMB, OLV = HexColor(th["red"]), HexColor(th["amber"]), HexColor(th["olive"])
    CARD, LINE, BG = HexColor(th["card"]), HexColor(th["line"]), HexColor(th["bg"])
    GRASS, FOREST, TREE = HexColor(th["grass"]), HexColor(th["forest"]), HexColor(th["tree"])
    MTN, MTN2 = HexColor(th["mtn"]), HexColor(th["mtn2"])
    WATER, WAVE = HexColor(th["water"]), HexColor(th["wave"])
    BRIDGE, PLANK, WALL = HexColor(th["bridge"]), HexColor(th["plank"]), HexColor(th["wall"])
    uic = _uic(book)
    lang = book.get("lang", "en")
    M = 16 * mm

    def aa(col, alpha):
        return Color(col.red, col.green, col.blue, alpha=alpha)

    def page_bg():
        c.setFillColor(BG)
        c.rect(0, 0, W, H, stroke=0, fill=1)

    def footer(pno):
        c.setStrokeColor(INK2); c.setLineWidth(1)
        c.line(M, M - 6, W - M, M - 6)
        c.setFont("Helvetica-Bold", 7.2); c.setFillColor(INK2)
        c.drawString(M, M - 16, f"CHAIN BOOK FORGE - UIC {uic}")
        c.drawRightString(W - M, M - 16, f"Page {pno} / {book['pages']}")

    def box(x, y, w, h, fill=CARD, stroke=INK, lw=1.6, r=6):
        c.setFillColor(fill); c.setStrokeColor(stroke); c.setLineWidth(lw)
        c.roundRect(x, y, w, h, r, stroke=1, fill=1)

    def wrap_text(text, font_name, font_size, max_w):
        lines, cur = [], ""
        for wd in text.split():
            test = (cur + " " + wd).strip()
            if not cur or stringWidth(test, font_name, font_size) <= max_w:
                cur = test
            else:
                lines.append(cur); cur = wd
        if cur:
            lines.append(cur)
        return lines

    def fit_size(text, font_name, size, max_w, min_size=5.2, step=0.25):
        while size > min_size and stringWidth(text, font_name, size) > max_w:
            size -= step
        return size

    def clip_text(text, font_name, size, max_w):
        if stringWidth(text, font_name, size) <= max_w:
            return text
        while text and stringWidth(text + "...", font_name, size) > max_w:
            text = text[:-1]
        return text + "..."

    def ascii_or(s, fallback):
        x = _ascii(s or "")
        bad = x.count("?")
        return fallback if (not x.strip() or bad > max(2, len(x) // 4)) else x

    # ---------- cover (stylish hero + how-to + mission index + field notes)
    page_bg()
    CM = 26 * mm
    ccw = W - 2 * CM
    c.setFillColor(CARD)
    p = c.beginPath(); p.moveTo(W, H * .30); p.lineTo(W, 0); p.lineTo(W * .42, 0); p.close()
    c.drawPath(p, stroke=0, fill=1)
    c.setStrokeColor(INK); c.setLineWidth(1.8)
    c.roundRect(5 * mm, 5 * mm, W - 10 * mm, H - 10 * mm, 10, stroke=1, fill=0)
    c.setStrokeColor(INK2); c.setLineWidth(.7)
    c.roundRect(6.4 * mm, 6.4 * mm, W - 12.8 * mm, H - 12.8 * mm, 7, stroke=1, fill=0)
    y = H - CM
    # top row: brand + UIC plate
    c.setFillColor(AMB); c.roundRect(CM, y - 26, 26, 26, 6, stroke=0, fill=1)
    c.setFillColor(INK); c.setFont("Helvetica-Bold", 11); c.drawCentredString(CM + 13, y - 18.5, "CK")
    c.setFont("Helvetica-Bold", 10.5); c.drawString(CM + 33, y - 10, "CHAIN BOOK FORGE")
    c.setFillColor(INK2); c.setFont("Helvetica-Bold", 6.2)
    c.drawString(CM + 33, y - 21, "* CHAIN KEY *  PENCIL ONLY - NO DICE - NO LUCK")
    pw, ph = 118, 30
    px_ = W - CM - pw
    c.setFillColor(INK); c.roundRect(px_, y - ph, pw, ph, 6, stroke=0, fill=1)
    c.setFillColor(AMB); c.setFont("Helvetica-Bold", 6.2)
    c.drawString(px_ + 9, y - 11, "BOOK UIC")
    c.setFillColor(BG); c.setFont("Helvetica-Bold", 10.2)
    c.drawString(px_ + 9, y - 24, uic)
    y -= 44
    # hero: kicker, title, accent rule, subtitle
    c.setFillColor(RED); c.setFont("Helvetica-Bold", 8)
    c.drawString(CM, y, "* CHAIN KEY WAR BOOK *")
    y -= 27
    title = ascii_or(book["title"], "SHADOW STRIKE - CHAIN KEY")
    tsize = 28.0
    while tsize > 20 and stringWidth(title, "Helvetica-Bold", tsize) > ccw:
        tsize -= 1
    title_lines = [title]
    if stringWidth(title, "Helvetica-Bold", tsize) > ccw:
        title_lines = wrap_text(title, "Helvetica-Bold", tsize, ccw)[:2]
    c.setFillColor(INK); c.setFont("Helvetica-Bold", tsize)
    for ln in title_lines:
        c.drawString(CM, y, ln)
        y -= tsize * 1.02
    c.setStrokeColor(AMB); c.setLineWidth(2.6); c.line(CM, y, CM + 96, y)
    c.setStrokeColor(RED); c.setLineWidth(2.6); c.line(CM + 98, y, CM + 126, y)
    y -= 18
    sub = ascii_or(book.get("subtitle", ""), "The Chain-Key War Book")
    c.setFillColor(INK2); c.setFont("Helvetica-Bold", 12)
    c.drawString(CM, y, clip_text(sub, "Helvetica-Bold", 12, ccw))
    y -= 24
    # chain example strip
    chain_items = ["K0 = 2 + 5 = 7", "K1 = 7 x 2 = 14", "K2 = 14 - 6 = 8", "[LOCK] VAULT"]
    xcur = CM; py = y
    cfs = 8.0
    while cfs > 6.8 and sum(stringWidth(s_, "Helvetica-Bold", cfs) + 14 for s_ in chain_items) + 3 * 17 > ccw:
        cfs -= 0.2
    for idx_, txt in enumerate(chain_items):
        w_ = stringWidth(txt, "Helvetica-Bold", cfs) + 14
        c.setFillColor(CARD)
        c.setStrokeColor(RED if idx_ == len(chain_items) - 1 else INK); c.setLineWidth(1.1)
        c.roundRect(xcur, py - 18, w_, 19, 4, stroke=1, fill=1)
        c.setFillColor(RED if idx_ == len(chain_items) - 1 else INK)
        c.setFont("Helvetica-Bold", cfs); c.drawString(xcur + 7, py - 12, txt)
        xcur += w_
        if idx_ < len(chain_items) - 1:
            c.setFillColor(RED); c.setFont("Helvetica-Bold", 9)
            c.drawString(xcur + 4, py - 12, "->"); xcur += 17
    y = py - 18 - 15
    # how to play
    c.setFillColor(AMB); c.rect(CM, y - 1, 2.5, 9, stroke=0, fill=1)
    c.setFillColor(RED); c.setFont("Helvetica-Bold", 7.5); c.drawString(CM + 7, y, "HOW TO PLAY")
    y -= 14
    gap = 5; cw4 = (ccw - 3 * gap) / 4; ch4 = 46
    steps_en = [("BASE", "Solve the gate question, write K0."),
                ("CHAIN", "Compute K1, K2 ... using the table rules."),
                ("ROUTE", "Draw a path to the cell with that number. One cell = one step."),
                ("VAULT", "After the last key, enter the [LOCK] cell.")]
    for i, (st, sd) in enumerate(steps_en):
        x = CM + i * (cw4 + gap)
        box(x, y - ch4, cw4, ch4, lw=1.1, r=5)
        c.setFillColor(RED); c.circle(x + 10, y - 10, 5.2, stroke=0, fill=1)
        c.setFillColor(BG); c.setFont("Helvetica-Bold", 6.2); c.drawCentredString(x + 10, y - 12.4, str(i + 1))
        c.setFillColor(INK); c.setFont("Helvetica-Bold", 7.4); c.drawString(x + 18, y - 12.5, st)
        c.setFillColor(INK2); c.setFont("Helvetica", 6.0)
        for k, ln in enumerate(wrap_text(sd, "Helvetica", 6.0, cw4 - 10)[:3]):
            c.drawString(x + 5, y - 23 - k * 7.4, ln)
    y -= ch4 + 13
    # middle row: mission index (left) + field notes (right)
    levels = [d for d in ("easy", "medium", "hard") if book["counts"].get(d)]
    order = [m for d in levels for m in book["missions"] if m["difficulty"] == d]
    mid_top = y
    mid_bot = CM + 52
    idx_w = ccw * 0.60
    notes_w = ccw - idx_w - 8
    box(CM, mid_bot, idx_w, mid_top - mid_bot, lw=1.3, r=7)
    c.setFillColor(AMB); c.rect(CM + 8, mid_top - 15, 2.5, 9, stroke=0, fill=1)
    c.setFillColor(RED); c.setFont("Helvetica-Bold", 7.5); c.drawString(CM + 15, mid_top - 14, "MISSIONS IN THIS BOOK")
    c.setFillColor(INK2); c.setFont("Helvetica-Bold", 6.2)
    c.drawRightString(CM + idx_w - 10, mid_top - 14, f"{len(order)} MISSIONS")
    list_top = mid_top - 24; card_bot = mid_bot + 8
    nmiss = len(order)
    cols_n = 2 if nmiss > 12 else 1
    rows_per = max(1, math.ceil(nmiss / cols_n))
    # secret-word letter boxes (under the list, inside the index card)
    wbw = 14.2 if nmiss > 24 else 18.4
    wgap = 3.2
    wcols = max(1, int((idx_w - 24 + wgap) // (wbw + wgap)))
    wrows = max(1, math.ceil(nmiss / wcols))
    wtot = wrows * wbw + (wrows - 1) * 2.2
    wcontent = 9 + 3 + wtot + 10
    row_h = max(13.0, min(33.0, (list_top - card_bot - wcontent - 12) / rows_per))
    col_w = (idx_w - 20) / cols_n
    tick_w = 17.0 if cols_n == 1 else 0.0
    for k, m in enumerate(order):
        cc_ = k // rows_per; rr_ = k % rows_per
        x = CM + 10 + cc_ * col_w
        yy_ = list_top - (rr_ + 1) * row_h
        base_ = yy_ + (row_h - 6.2) / 2 + .4
        c.setFillColor(INK2); c.setFont("Helvetica-Bold", 6.2)
        c.drawString(x, base_, m["no"])
        c.setFillColor(OLV if m["difficulty"] == "easy" else AMB if m["difficulty"] == "medium" else RED)
        c.circle(x + 15, yy_ + row_h / 2, 2.2, stroke=0, fill=1)
        meta_w = 0.0
        if cols_n == 1:
            meta = _ascii(f"{m['n']}x{m['n']}  <={m['limit']}")
            c.setFillColor(INK2); c.setFont("Helvetica-Bold", 5.9)
            meta_w = stringWidth(meta, "Helvetica-Bold", 5.9)
            c.drawRightString(x + col_w - 8 - tick_w, yy_ + (row_h - 5.9) / 2 + .4, meta)
            for ti, tc_ in enumerate((AMB, HexColor("#8a8f98"), HexColor("#a0602f"))):
                c.setStrokeColor(tc_); c.setLineWidth(.7)
                c.circle(x + col_w - 10.2 - (2 - ti) * 5.2, yy_ + row_h / 2, 2.1, stroke=1, fill=0)
        nm = clip_text(_ascii(m["name_en"]), "Helvetica-Bold", 7.2,
                       col_w - 22 - meta_w - (tick_w if cols_n == 1 else 4))
        c.setFillColor(INK); c.setFont("Helvetica-Bold", 7.2)
        c.drawString(x + 21, base_ + .2, nm)
    # secret-word block: dashed rule right under the list, content centred in the leftover space
    reg_top = list_top - rows_per * row_h - 4
    c.setStrokeColor(INK2); c.setLineWidth(.8); c.setDash(2, 2)
    c.line(CM + 10, reg_top, CM + idx_w - 10, reg_top); c.setDash()
    wtop = (reg_top + card_bot) / 2 + wcontent / 2
    c.setFillColor(AMB); c.rect(CM + 10, wtop - 9, 2.5, 8, stroke=0, fill=1)
    c.setFillColor(RED); c.setFont("Helvetica-Bold", 6.6); c.drawString(CM + 16, wtop - 8.2, "SECRET WORD")
    boxes_top = wtop - 12
    for i in range(nmiss):
        wr_, wc_ = divmod(i, wcols)
        cnt = min(wcols, nmiss - wr_ * wcols)
        wrow = cnt * wbw + (cnt - 1) * wgap
        bx_ = CM + (idx_w - wrow) / 2 + wc_ * (wbw + wgap)
        by_ = boxes_top - (wr_ + 1) * wbw - wr_ * 2.2
        c.setFillColor(BG); c.setStrokeColor(INK); c.setLineWidth(1.0)
        c.roundRect(bx_, by_, wbw, wbw, 2.2, stroke=1, fill=1)
        c.setFillColor(INK2); c.setFont("Helvetica-Bold", 4.6 if nmiss > 24 else 5.2)
        c.drawString(bx_ + 1.7, by_ + wbw - (5.0 if nmiss > 24 else 5.8), str(order[i]["no"]))
    boxes_bot = boxes_top - wtot
    hint = "Secret word = final answer: one letter from each last key (A-Z). Verify in Vault."
    hf = fit_size(hint, "Helvetica-Bold", 5.7, idx_w - 24, 4.6)
    c.setFillColor(INK2); c.setFont("Helvetica-Bold", hf)
    c.drawCentredString(CM + idx_w / 2, boxes_bot - 6.0, hint)
    # field notes card
    nx = CM + idx_w + 8
    box(nx, mid_bot, notes_w, mid_top - mid_bot, lw=1.3, r=7)
    c.setFillColor(AMB); c.rect(nx + 8, mid_top - 15, 2.5, 9, stroke=0, fill=1)
    c.setFillColor(RED); c.setFont("Helvetica-Bold", 7.5); c.drawString(nx + 15, mid_top - 14, "FIELD NOTES")
    ix = nx + 10; iw = notes_w - 20
    notes_bot = mid_bot + 8
    ny = mid_top - 30
    c.setFillColor(INK2); c.setFont("Helvetica-Bold", 6.0); c.drawString(ix, ny, "MEDAL SCORING"); ny -= 10
    c.setFillColor(INK); c.setFont("Helvetica-Bold", 6.5)
    c.drawString(ix, ny, "GOLD ***    SILVER **    BRONZE *"); ny -= 8.5
    c.setFillColor(INK2); c.setFont("Helvetica", 5.8)
    c.drawString(ix, ny, "Finish within the step limit for bronze."); ny -= 15
    c.setFillColor(INK2); c.setFont("Helvetica-Bold", 6.0); c.drawString(ix, ny, "LEGEND"); ny -= 10
    legend = [("Forest - blocks sight", FOREST), ("Mountain - blocked", MTN2),
              ("River - blocked", WAVE), ("Bridge - cross", BRIDGE),
              ("Wall - blocked", WALL), ("Red - guard sight", RED),
              ("Vault - goal", RED)]
    half = (len(legend) + 1) // 2
    for li, (lbl, col_) in enumerate(legend):
        cx_ = ix + (li // half) * (iw / 2)
        yy_ = ny - (li % half) * 9.2
        c.setFillColor(col_); c.roundRect(cx_, yy_ - 1, 5.2, 5.2, 1, stroke=0, fill=1)
        c.setFillColor(INK2); c.setFont("Helvetica", 5.9); c.drawString(cx_ + 8, yy_ - .6, lbl)
    ny -= half * 9.2 + 5

    # ---- example mini map (3x3 worked mission)
    ex_lines = [("Gate: 4 x 5 = 20", INK2, 0), ("K1 = 20 + 4 = 24", INK2, 0),
                ("K2 = 24 / 2 = 12", INK2, 0), ("K3 = 12 - 5 = 7", INK2, 0),
                ("YOU > 24 > 12 > 7 > VAULT", RED, 1)]

    def draw_example(top_y):
        c.setFillColor(INK2); c.setFont("Helvetica-Bold", 6.0)
        c.drawString(ix, top_y - 6, "EXAMPLE - ONE MISSION")
        ms = 58.0
        my0 = top_y - 14.0 - ms
        mx0 = ix
        cell = ms / 3
        c.setFillColor(CARD); c.setStrokeColor(INK); c.setLineWidth(1.0)
        c.roundRect(mx0 - 2.5, my0 - 2.5, ms + 5, ms + 5, 3.5, stroke=1, fill=1)
        c.setFillColor(GRASS); c.rect(mx0, my0, ms, ms, stroke=0, fill=1)
        c.setFillColor(Color(0, 0, 0, alpha=.04))
        for gy_ in range(3):
            for gx_ in range(3):
                if (gx_ + gy_) % 2 == 0:
                    c.rect(mx0 + gx_ * cell, my0 + (2 - gy_) * cell, cell, cell, stroke=0, fill=1)
        # route (under the numbers)
        pts = [(0, 2), (0, 1), (1, 1), (2, 1), (2, 2)]
        c.setStrokeColor(aa(AMB, .8)); c.setLineWidth(3.0); c.setLineCap(1); c.setLineJoin(1)
        p = c.beginPath()
        for k, (px_, py_) in enumerate(pts):
            X = mx0 + px_ * cell + cell / 2; Y = my0 + (2 - py_) * cell + cell / 2
            (p.moveTo if k == 0 else p.lineTo)(X, Y)
        c.drawPath(p, stroke=1, fill=0)
        c.setLineCap(0); c.setLineJoin(0)
        # YOU cell (0,2) and vault cell (2,2)
        c.setFillColor(aa(OLV, .3)); c.rect(mx0, my0, cell, cell, stroke=0, fill=1)
        c.setFillColor(OLV)
        c.circle(mx0 + cell / 2, my0 + cell * .64, cell * .15, stroke=0, fill=1)
        c.setFillColor(CARD); c.circle(mx0 + cell / 2, my0 + cell * .64, cell * .055, stroke=0, fill=1)
        c.setFillColor(OLV); c.roundRect(mx0 + cell * .13, my0 + cell * .16, cell * .74, cell * .25, cell * .1, stroke=0, fill=1)
        c.setFillColor(CARD); c.setFont("Helvetica-Bold", 4.4)
        c.drawCentredString(mx0 + cell / 2, my0 + cell * .225, "YOU")
        vx_, vy_ = mx0 + 2 * cell, my0
        c.setFillColor(aa(RED, .16)); c.rect(vx_, vy_, cell, cell, stroke=0, fill=1)
        c.setStrokeColor(RED); c.setLineWidth(1.2); c.setLineCap(1)
        c.arc(vx_ + cell * .36, vy_ + cell * .50, vx_ + cell * .64, vy_ + cell * .80, 0, 180)
        c.line(vx_ + cell * .36, vy_ + cell * .52, vx_ + cell * .36, vy_ + cell * .65)
        c.line(vx_ + cell * .64, vy_ + cell * .52, vx_ + cell * .64, vy_ + cell * .65)
        c.setLineCap(0)
        c.setFillColor(RED); c.roundRect(vx_ + cell * .27, vy_ + cell * .22, cell * .46, cell * .34, cell * .07, stroke=0, fill=1)
        # numbers with card halo
        nums = {(0, 0): "41", (1, 0): "30", (2, 0): "66", (0, 1): "24", (1, 1): "12", (2, 1): "7", (1, 2): "55"}
        nfs = 8.2
        for (px_, py_), txt in nums.items():
            X = mx0 + px_ * cell + cell / 2; Y = my0 + (2 - py_) * cell + cell * .5 - nfs * .34
            c.setFont("Helvetica-Bold", nfs); c.setFillColor(CARD)
            for dx_, dy_ in ((.8, 0), (-.8, 0), (0, .8), (0, -.8), (.6, .6), (-.6, .6), (.6, -.6), (-.6, -.6)):
                c.drawCentredString(X + dx_, Y + dy_, txt)
            c.setFillColor(INK); c.drawCentredString(X, Y, txt)
        # grid + border
        c.setStrokeColor(aa(INK, .35)); c.setLineWidth(.45)
        for k in range(1, 3):
            c.line(mx0 + k * cell, my0, mx0 + k * cell, my0 + ms)
            c.line(mx0, my0 + k * cell, mx0 + ms, my0 + k * cell)
        c.setStrokeColor(INK); c.setLineWidth(.9); c.rect(mx0, my0, ms, ms, stroke=1, fill=0)
        # steps on the right of the mini map
        lx_ = mx0 + ms + 8; lw_ = iw - ms - 8
        ly_ = my0 + ms / 2 + (len(ex_lines) - 1) * 8.0 / 2 - 5.0
        for txt, col_, bold in ex_lines:
            fs_ = fit_size(txt, "Helvetica-Bold" if bold else "Helvetica", 5.8, lw_, 4.4)
            c.setFillColor(col_); c.setFont("Helvetica-Bold" if bold else "Helvetica", fs_)
            c.drawString(lx_, ly_, txt)
            ly_ -= 8.0

    tip = ("Each key is born from the previous key. One mistake corrupts every later key "
           "and sends you to the wrong cell - and you only find out at the end.")
    tip_lines = wrap_text(tip, "Helvetica", 5.9, iw)[:4]
    ck_items = ["Pencil + eraser ready (never erase a key!)",
                "Print at 100% - no fit-to-page shrinking",
                "Cut sheets apart on the dashed lines",
                "Keep your UIC safe - you need it for the Vault"]
    vnote = ("VAULT: the answer page is NOT in this book. Retrieve it on the server "
             "with this book's UIC.")
    vlines = wrap_text(vnote, "Helvetica-Bold", 6.0, iw)[:3]

    def draw_chain(top_y):
        c.setFillColor(INK2); c.setFont("Helvetica-Bold", 6.0)
        c.drawString(ix, top_y - 6, "HOW THE CHAIN WORKS")
        c.setFillColor(INK2); c.setFont("Helvetica", 5.9)
        for k, ln in enumerate(tip_lines):
            c.drawString(ix, top_y - 15.5 - k * 8, ln)

    def draw_check(top_y):
        c.setFillColor(INK2); c.setFont("Helvetica-Bold", 6.0)
        c.drawString(ix, top_y - 6, "BEFORE YOU START")
        c.setFillColor(INK2); c.setFont("Helvetica-Bold", 5.9)
        for k, itm in enumerate(ck_items):
            yy_ = top_y - 15.5 - k * 8
            c.setStrokeColor(INK2); c.setLineWidth(.7)
            c.rect(ix, yy_ - .8, 4.8, 4.8, stroke=1, fill=0)
            c.setFillColor(INK2)
            c.drawString(ix + 8, yy_, clip_text(itm, "Helvetica-Bold", 5.9, iw - 9))

    ex_h = 14 + 58.0
    ch_h = 9.5 + len(tip_lines) * 8
    ck_h = 9.5 + len(ck_items) * 8
    v_h = 9 + (len(vlines) - 1) * 7.6 + 2
    v_top = notes_bot + v_h
    mid_free = (ny - 4) - (v_top + 8) - (ex_h + ch_h + ck_h)
    ngap = max(5.0, mid_free / 4.0)
    cur = ny - 4 - ngap
    draw_example(cur); cur -= ex_h + ngap
    draw_chain(cur); cur -= ch_h + ngap
    draw_check(cur)
    # vault note pinned at the card bottom
    c.setStrokeColor(RED); c.setLineWidth(.8); c.setDash(2, 2)
    c.line(ix, v_top, ix + iw, v_top); c.setDash()
    c.setFillColor(RED); c.setFont("Helvetica-Bold", 6.0)
    for k, ln in enumerate(vlines):
        c.drawString(ix, v_top - 9 - k * 7.6, ln)
    # bottom row: commander + meta
    by_ = CM
    obw = ccw * 0.56
    box(CM, by_, obw, 42, lw=1.3, r=6)
    c.setFillColor(INK2); c.setFont("Helvetica-Bold", 6.3); c.drawString(CM + 10, by_ + 30, "COMMANDER")
    c.setStrokeColor(INK2); c.setLineWidth(.8); c.setDash(2, 2)
    c.line(CM + 10, by_ + 14, CM + obw - 10, by_ + 14); c.setDash()
    if book.get("owner"):
        onm = ascii_or(book.get("owner"), "")
        if onm:
            c.setFillColor(INK); c.setFont("Helvetica-Bold", 11)
            c.drawString(CM + 12, by_ + 18, clip_text(onm, "Helvetica-Bold", 11, obw - 26))
    mbx = CM + obw + 8; mbw = ccw - obw - 8
    box(mbx, by_, mbw, 42, lw=1.3, r=6)
    c.setFillColor(INK2); c.setFont("Helvetica-Bold", 6.1)
    c.drawString(mbx + 10, by_ + 29, f"SEED {book['seed']}  -  {len(book['missions'])} MISSIONS  -  {book['pages']} PAGES")
    c.setFont("Helvetica", 6.0)
    c.drawString(mbx + 10, by_ + 18, f"Easy {book['counts']['easy']}  /  Medium {book['counts']['medium']}  /  Hard {book['counts']['hard']}")
    c.drawString(mbx + 10, by_ + 8, "2 games per page - cut on the dashed line.")
    footer(1)
    c.showPage()

    # ---------- missions: two games per page (cut apart), easy -> medium -> hard
    area_top, area_bottom = H - M + 6, M + 2
    cut_gap = 10.0
    slot_h = (area_top - area_bottom - cut_gap) / 2
    cw = W - 2 * M

    def draw_half(m, pno, y_top):
        # title strip
        c.setFillColor(RED); c.setFont("Helvetica-Bold", 6.8)
        c.drawString(M, y_top - 7, _ascii(f"MISSION {m['no']} - {m['difficulty'].upper()}"))
        c.setFillColor(INK2); c.setFont("Helvetica-Bold", 7)
        c.drawRightString(W - M, y_top - 7, _ascii(f"{m['n']}x{m['n']} - {len(m['keys'])} links"))
        c.setFillColor(INK); c.setFont("Helvetica-Bold", 13.5)
        c.drawString(M, y_top - 20, _ascii(f"Mission {m['no']} - {m['name_en']}")[:64])
        c.setStrokeColor(INK); c.setLineWidth(1.8)
        c.line(M, y_top - 25, W - M, y_top - 25)
        # brief (at most two lines; skip if it cannot be shown without '?' garbage)
        btxt = html.unescape(re.sub(r"<[^>]+>", " ", m.get("brief", "") or ""))
        btxt = _ascii(" ".join(btxt.split()))
        lines = wrap_text(btxt, "Helvetica", 7.2, cw - 10)[:2] if btxt.count("?") <= max(3, len(btxt) // 4) else []
        by = y_top - 36
        if lines:
            bh = len(lines) * 8.6 + 4
            c.setFillColor(AMB)
            c.rect(M, by - bh + 7, 2.6, bh, stroke=0, fill=1)
            c.setFillColor(INK2); c.setFont("Helvetica", 7.2)
            for k, ln in enumerate(lines):
                c.drawString(M + 7, by - k * 8.6, ln)
            by -= bh - 4
        # per-game footer strip
        c.setStrokeColor(INK2); c.setLineWidth(.6); c.setDash(1, 2)
        c.line(M, y_top - slot_h + 13, W - M, y_top - slot_h + 13); c.setDash()
        c.setFillColor(INK2); c.setFont("Helvetica-Bold", 6.2)
        c.drawString(M, y_top - slot_h + 3, _ascii(f"CHAIN KEY - MISSION {m['no']} - UIC {uic}"))
        c.drawRightString(W - M, y_top - slot_h + 3, f"Page {pno} / {book['pages']}")
        content_top = by - 6
        content_bot = y_top - slot_h + 18
        ch = content_top - content_bot

        # ---- map (left): bigger card with frame, texture, coordinate bands
        n = m["n"]
        rw = min(192.0, cw * 0.38)
        tx = W - M - rw
        map_aw = cw - rw - 10
        mgn = 15.0
        cs = max(12.0, min((map_aw - 2 * mgn) / n, (ch - 2 * mgn) / n, 46.0))
        map_w = cs * n
        card_w = map_w + 2 * mgn
        fx_ = M + (map_aw - card_w) / 2
        fy_ = content_bot + (ch - card_w) / 2
        gx, gy = fx_ + mgn, fy_ + mgn
        # card frame
        c.setFillColor(aa(INK, .16))
        c.roundRect(fx_ + 1.5, fy_ - 1.5, card_w, card_w, 6, stroke=0, fill=1)
        c.setFillColor(CARD); c.setStrokeColor(INK); c.setLineWidth(1.3)
        c.roundRect(fx_, fy_, card_w, card_w, 6, stroke=1, fill=1)
        c.setStrokeColor(INK2); c.setLineWidth(.5)
        c.rect(fx_ + 2.5, fy_ + 2.5, card_w - 5, card_w - 5, stroke=1, fill=0)
        c.setStrokeColor(AMB); c.setLineWidth(1.2)
        for (cx_, cy_, dx, dy) in ((fx_ + 4, fy_ + card_w - 4, 1, -1), (fx_ + card_w - 4, fy_ + card_w - 4, -1, -1),
                                   (fx_ + 4, fy_ + 4, 1, 1), (fx_ + card_w - 4, fy_ + 4, -1, 1)):
            p = c.beginPath(); p.moveTo(cx_ + dx * 7, cy_); p.lineTo(cx_ + dx * 2, cy_); p.lineTo(cx_ + dx * 2, cy_ + dy * 7)
            c.drawPath(p, stroke=1, fill=0)
        # grass + subtle checker texture
        c.setFillColor(GRASS); c.rect(gx, gy, map_w, map_w, stroke=0, fill=1)
        c.setFillColor(Color(0, 0, 0, alpha=.035))
        for yy_i in range(n):
            for xx_i in range(n):
                if (xx_i + yy_i) % 2 == 0:
                    c.rect(gx + xx_i * cs, gy + (n - 1 - yy_i) * cs, cs, cs, stroke=0, fill=1)
        cells = {(cc["x"], cc["y"]): cc for cc in m["cells"]}
        for (x, yy_), cc in cells.items():
            X, Y = gx + x * cs, gy + (n - 1 - yy_) * cs
            t = cc["terrain"]
            if t == "forest":
                c.setFillColor(FOREST); c.rect(X, Y, cs, cs, stroke=0, fill=1)
                for (ox, oy, sc) in ((.27, .20, .46), (.76, .50, .32)):
                    bx, byy, k = X + ox * cs, Y + oy * cs, cs * sc
                    c.setFillColor(PLANK); c.rect(bx - k * .12, byy, k * .24, k * .22, stroke=0, fill=1)
                    c.setFillColor(TREE)
                    p = c.beginPath(); p.moveTo(bx, byy + k * .86)
                    p.lineTo(bx - k * .46, byy + k * .06); p.lineTo(bx + k * .46, byy + k * .06); p.close()
                    c.drawPath(p, stroke=0, fill=1)
                    p = c.beginPath(); p.moveTo(bx, byy + k * 1.12)
                    p.lineTo(bx - k * .32, byy + k * .46); p.lineTo(bx + k * .32, byy + k * .46); p.close()
                    c.setFillColor(aa(TREE, .78)); c.drawPath(p, stroke=0, fill=1)
            elif t == "mtn":
                c.setFillColor(MTN); c.rect(X, Y, cs, cs, stroke=0, fill=1)
                p = c.beginPath(); p.moveTo(X + cs * .04, Y + cs * .12)
                p.lineTo(X + cs * .36, Y + cs * .76); p.lineTo(X + cs * .56, Y + cs * .44)
                p.lineTo(X + cs * .68, Y + cs * .58); p.lineTo(X + cs * .96, Y + cs * .12); p.close()
                c.setFillColor(MTN2); c.drawPath(p, stroke=0, fill=1)
                p = c.beginPath(); p.moveTo(X + cs * .275, Y + cs * .60)
                p.lineTo(X + cs * .36, Y + cs * .76); p.lineTo(X + cs * .445, Y + cs * .60)
                p.lineTo(X + cs * .39, Y + cs * .64); p.lineTo(X + cs * .34, Y + cs * .58)
                p.lineTo(X + cs * .31, Y + cs * .63); p.close()
                c.setFillColor(aa(CARD, .85)); c.drawPath(p, stroke=0, fill=1)
                p = c.beginPath(); p.moveTo(X + cs * .625, Y + cs * .46)
                p.lineTo(X + cs * .68, Y + cs * .58); p.lineTo(X + cs * .735, Y + cs * .46)
                p.lineTo(X + cs * .69, Y + cs * .49); p.close()
                c.setFillColor(aa(CARD, .7)); c.drawPath(p, stroke=0, fill=1)
            elif t in ("river", "bridge"):
                c.setFillColor(WATER); c.rect(X, Y, cs, cs, stroke=0, fill=1)
                c.setStrokeColor(WAVE); c.setLineWidth(max(.8, cs * .035))
                for k in range(3):
                    yb = Y + cs * (.2 + .3 * k)
                    p = c.beginPath(); p.moveTo(X + cs * .06, yb)
                    p.curveTo(X + cs * .2, yb + cs * .15, X + cs * .3, yb - cs * .15, X + cs * .44, yb)
                    p.curveTo(X + cs * .58, yb + cs * .15, X + cs * .7, yb - cs * .15, X + cs * .84, yb)
                    c.drawPath(p, stroke=1, fill=0)
                if t == "bridge":
                    c.setFillColor(BRIDGE); c.setStrokeColor(PLANK); c.setLineWidth(.8)
                    c.roundRect(X + cs * .27, Y + cs * .05, cs * .46, cs * .9, cs * .05, stroke=1, fill=1)
                    c.setStrokeColor(aa(PLANK, .8)); c.setLineWidth(.8)
                    for k in range(1, 5):
                        yy2 = Y + cs * (.05 + .9 * k / 5)
                        c.line(X + cs * .29, yy2, X + cs * .71, yy2)
                    c.setStrokeColor(PLANK); c.setLineWidth(max(1.2, cs * .04))
                    c.line(X + cs * .27, Y + cs * .1, X + cs * .27, Y + cs * .9)
                    c.line(X + cs * .73, Y + cs * .1, X + cs * .73, Y + cs * .9)
            elif t == "wall":
                c.setFillColor(WALL); c.rect(X, Y, cs, cs, stroke=0, fill=1)
                c.setStrokeColor(aa(INK2, .5)); c.setLineWidth(.7)
                for k in range(1, 4):
                    c.line(X, Y + cs * k / 4, X + cs, Y + cs * k / 4)
                for k in range(4):
                    off = cs * (.25 if k % 2 == 0 else .5)
                    for ox in (off, off + cs * .5):
                        if ox < cs:
                            c.line(X + ox, Y + cs * k / 4, X + ox, Y + cs * (k + 1) / 4)
            if cc["sight"]:
                c.setFillColor(Color(.91, .28, .25, alpha=.2)); c.rect(X + 1, Y + 1, cs - 2, cs - 2, stroke=0, fill=1)
                c.setStrokeColor(RED); c.setLineWidth(.9); c.setDash(2.2, 1.6)
                c.rect(X + 2, Y + 2, cs - 4, cs - 4, stroke=1, fill=0); c.setDash()
            if t == "guard":
                cx_, cy_ = X + cs / 2, Y + cs / 2
                c.setFillColor(aa(RED, .16)); c.circle(cx_, cy_, cs * .3, stroke=0, fill=1)
                pts = [(cx_, cy_ + cs * .28), (cx_ + cs * .21, cy_ + cs * .17), (cx_ + cs * .21, cy_ - cs * .04),
                       (cx_, cy_ - cs * .27), (cx_ - cs * .21, cy_ - cs * .04), (cx_ - cs * .21, cy_ + cs * .17)]
                p = c.beginPath(); p.moveTo(*pts[0])
                for pt in pts[1:]:
                    p.lineTo(*pt)
                p.close(); c.setFillColor(RED); c.setStrokeColor(CARD); c.setLineWidth(.8)
                c.drawPath(p, stroke=1, fill=1)
                c.setFillColor(CARD); c.setFont("Helvetica-Bold", max(5.0, cs * .32))
                c.drawCentredString(cx_, cy_ - cs * .11, "!")
            if (x, yy_) == tuple(m["start"]):
                c.setFillColor(aa(OLV, .3)); c.rect(X, Y, cs, cs, stroke=0, fill=1)
                c.setFillColor(OLV); c.setStrokeColor(CARD); c.setLineWidth(1)
                c.circle(X + cs / 2, Y + cs * .64, cs * .155, stroke=1, fill=1)
                c.setFillColor(CARD); c.circle(X + cs / 2, Y + cs * .64, cs * .055, stroke=0, fill=1)
                c.setFillColor(OLV); c.roundRect(X + cs * .13, Y + cs * .16, cs * .74, cs * .25, cs * .12, stroke=0, fill=1)
                c.setFillColor(CARD); c.setFont("Helvetica-Bold", max(4.2, cs * .17))
                c.drawCentredString(X + cs / 2, Y + cs * .22, "YOU")
            elif (x, yy_) == tuple(m["vault"]):
                c.setFillColor(aa(RED, .16)); c.rect(X, Y, cs, cs, stroke=0, fill=1)
                c.setFillColor(aa(RED, .13)); c.circle(X + cs / 2, Y + cs * .48, cs * .36, stroke=0, fill=1)
                c.setStrokeColor(RED); c.setLineWidth(max(1.5, cs * .075)); c.setLineCap(1)
                c.arc(X + cs * .36, Y + cs * .53, X + cs * .64, Y + cs * .81, 0, 180)
                c.line(X + cs * .36, Y + cs * .55, X + cs * .36, Y + cs * .67)
                c.line(X + cs * .64, Y + cs * .55, X + cs * .64, Y + cs * .67)
                c.setLineCap(0)
                c.setFillColor(RED); c.roundRect(X + cs * .27, Y + cs * .24, cs * .46, cs * .34, cs * .07, stroke=0, fill=1)
                c.setFillColor(CARD); c.circle(X + cs / 2, Y + cs * .44, cs * .048, stroke=0, fill=1)
                c.rect(X + cs * .485, Y + cs * .34, cs * .03, cs * .085, stroke=0, fill=1)
                c.setFillColor(CARD); c.setStrokeColor(RED); c.setLineWidth(.8)
                c.roundRect(X + cs * .2, Y + cs * .11, cs * .6, cs * .1, cs * .03, stroke=1, fill=1)
            elif cc["num"] is not None:
                num = str(cc["num"])
                nfs = max(6.2, cs * .36)
                c.setFont("Helvetica-Bold", nfs)
                c.setFillColor(CARD)
                for dx_, dy_ in ((.7, 0), (-.7, 0), (0, .7), (0, -.7)):
                    c.drawCentredString(X + cs / 2 + dx_, Y + cs * .5 - nfs * .3 + dy_, num)
                c.setFillColor(INK); c.drawCentredString(X + cs / 2, Y + cs * .5 - nfs * .3, num)
        # grid + border + coordinates
        c.setStrokeColor(aa(INK, .28)); c.setLineWidth(.4)
        for k in range(n + 1):
            c.line(gx + k * cs, gy, gx + k * cs, gy + map_w)
            c.line(gx, gy + k * cs, gx + map_w, gy + k * cs)
        c.setStrokeColor(INK); c.setLineWidth(1.4)
        c.rect(gx, gy, map_w, map_w, stroke=1, fill=0)
        lf = max(5.2, min(7.4, cs * .2))
        c.setFillColor(INK2); c.setFont("Helvetica-Bold", lf)
        for k in range(n):
            c.drawCentredString(gx + k * cs + cs / 2, gy + map_w + 6.5, "ABCDEFGH"[k])
            c.drawCentredString(gx - 7.0, gy + (n - 1 - k) * cs + cs * .5 - lf * .33, str(k + 1))

        # ---- right column: gate, narrow rule table, warning, step track, medals
        ry = content_top
        gate_h = 48 if m["base"].get("hint_en") else 36
        box(tx, ry - gate_h, rw, gate_h, stroke=AMB, lw=1.3, r=5)
        c.setFillColor(RED); c.setFont("Helvetica-Bold", 5.9)
        c.drawString(tx + 6, ry - 9, _ascii(f"GATE ({m['base']['topic_en']}) - BASE KEY K0")[:44])
        qtext = _ascii(m["base"]["q_en"])
        qf = fit_size(qtext, "Helvetica-Bold", 8.8, rw - 62, 6.0)
        c.setFillColor(INK); c.setFont("Helvetica-Bold", qf)
        c.drawString(tx + 6, ry - 22, qtext)
        if m["base"].get("hint_en"):
            htxt = "Hint: " + _ascii(m["base"]["hint_en"])
            hf = fit_size(htxt, "Helvetica", 5.6, rw - 12, 4.4)
            c.setFillColor(INK2); c.setFont("Helvetica", hf)
            c.drawString(tx + 6, ry - 38, htxt)
        box(tx + rw - 50, ry - gate_h + 4, 44, 22, stroke=RED, lw=1.4, r=4)
        c.setFillColor(RED); c.setFont("Helvetica-Bold", 6.2)
        c.drawCentredString(tx + rw - 28, ry - gate_h + 12, "K0 = ___")
        # rule table (narrower than the column, centred; rows stretch to fill the slot)
        ry -= gate_h + 5
        tw = rw * 0.88
        tbx = tx + (rw - tw) / 2
        n_ops = max(1, len(m["ops"]))
        hdr_h = 13.0
        row_h = max(12.0, min(33.0, (ch - 136.0) / n_ops))
        c.setFillColor(INK); c.rect(tbx, ry - hdr_h, tw, hdr_h, stroke=0, fill=1)
        c.setFillColor(BG); c.setFont("Helvetica-Bold", 6.0)
        for lbl, ox in (("STEP", 0), ("RULE", .15), ("KEY", .62)):
            c.drawString(tbx + tw * ox + 4, ry - hdr_h + 4, lbl)
        ry -= hdr_h
        for j, op in enumerate(m["ops"]):
            ry -= row_h
            c.setStrokeColor(INK2); c.setLineWidth(.6); c.setFillColor(CARD)
            c.rect(tbx, ry, tw, row_h, stroke=1, fill=1)
            ty_ = ry + (row_h - 5.1) / 2
            c.setFillColor(INK); c.setFont("Helvetica-Bold", 7.0)
            c.drawString(tbx + 4, ty_, str(j + 1))
            c.drawString(tbx + tw * .15 + 3, ty_, _ascii(f"K{j} {op['label']}"))
            c.setFillColor(BG); c.setStrokeColor(INK2); c.setLineWidth(.6)
            c.rect(tbx + tw * .62 + 2.5, ry + 2.4, tw * .38 - 5, row_h - 4.8, stroke=1, fill=1)
        # warning
        ry -= 10
        c.setFillColor(RED); c.setFont("Helvetica-Bold", 6.3)
        c.drawString(tx, ry, "! Do not erase. Vault is separate (server, UIC).")
        # step track
        ry -= 12
        c.setFillColor(INK); c.setFont("Helvetica-Bold", 6.9)
        trk_lbl = _ascii(f"STEPS (max {m['limit']}):")
        c.drawString(tx, ry + 1, trk_lbl)
        bx0 = tx + stringWidth(trk_lbl, "Helvetica-Bold", 6.9) + 5
        for k in range(m["limit"]):
            bx = bx0 + k * 10.4
            c.setStrokeColor(RED if (k + 1) % 5 == 0 else INK); c.setLineWidth(1.0)
            c.setFillColor(BG); c.rect(bx, ry - 1.0, 8.6, 8.6, stroke=1, fill=1)
        # medals
        ry -= 12
        m1 = _ascii(f"GOLD <= {m['gold']} steps (***)   SILVER <= {m['silver']} (**)")
        f1s = fit_size(m1, "Helvetica-Bold", 6.5, rw, 5.2)
        c.setFillColor(INK); c.setFont("Helvetica-Bold", f1s); c.drawString(tx, ry, m1)
        ry -= 8.5
        c.setFillColor(INK2); c.setFont("Helvetica", 6.3)
        c.drawString(tx, ry, _ascii(f"* BRONZE: finish within {m['limit']} steps"))
        # result strip pinned to the bottom of the column
        sy = content_bot
        c.setFillColor(CARD); c.setStrokeColor(INK2); c.setLineWidth(.8)
        c.setDash(2.2, 1.8); c.roundRect(tx, sy, rw, 13, 3.5, stroke=1, fill=1); c.setDash()
        lbl1 = "WHEN DONE:"
        lbl2 = "Steps ____  -  Medal: Gold / Silver / Bronze"
        sfs = min(fit_size(lbl1, "Helvetica-Bold", 5.7, rw * 0.30),
                  fit_size(lbl2, "Helvetica-Bold", 5.7, rw * 0.67))
        c.setFillColor(INK2); c.setFont("Helvetica-Bold", sfs)
        c.drawString(tx + 5, sy + 4.3, lbl1)
        c.setFillColor(INK)
        c.drawRightString(tx + rw - 5, sy + 4.3, lbl2)

    pno = 1
    for i in range(0, len(order), 2):
        pno += 1
        page_bg(); footer(pno)
        pair = order[i:i + 2]
        draw_half(pair[0], pno, area_top)
        if len(pair) == 2:
            draw_half(pair[1], pno, area_top - slot_h - cut_gap)
            cy_mid = area_top - slot_h - cut_gap / 2
            c.setStrokeColor(INK2); c.setLineWidth(.8); c.setDash(3, 3)
            c.line(M, cy_mid, W - M, cy_mid); c.setDash()
            c.setFillColor(BG); c.rect(W / 2 - 17, cy_mid - 4.5, 34, 9, stroke=0, fill=1)
            c.setFillColor(INK2); c.setFont("Helvetica-Bold", 5.5)
            c.drawCentredString(W / 2, cy_mid - 2, "CUT HERE")
        c.showPage()

    c.save()
    return buf.getvalue()


def _reportlab_vault_pdf(book: dict) -> bytes:
    """Standalone Key Book / Vault PDF mirroring vault_html: ALL KEYS table,
    seal check, letter check and secret-word boxes (1/2/3 pages by mission count)."""
    from reportlab.lib.pagesizes import A4, letter
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas
    from reportlab.lib.colors import HexColor

    th = THEMES.get(book.get("theme", "light"), THEMES["light"])
    if book.get("theme") == "dark":
        th = THEMES["light"]
    size = A4 if book.get("page_size", "A4") == "A4" else letter
    W, H = size
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=size)
    INK, INK2 = HexColor(th["ink"]), HexColor(th["ink2"])
    RED, BG, CARD = HexColor(th["red"]), HexColor(th["bg"]), HexColor(th["card"])
    M = 16 * mm
    CW = W - 2 * M
    uic = _uic(book)
    missions = sorted(book.get("missions", []),
                      key=lambda m: (m.get("idx", 0), m.get("no", "")))
    n = len(missions)
    maxk = max([len(m.get("keys") or []) for m in missions] or [1])
    one = n <= 6
    three = n > 24
    two = (not one) and (not three)
    npages = 1 if one else (2 if two else 3)
    bottom = M + 6

    def box(x, y, w, h, fill=CARD, stroke=INK, lw=1.6, r=6):
        c.setFillColor(fill); c.setStrokeColor(stroke); c.setLineWidth(lw)
        c.roundRect(x, y, w, h, r, stroke=1, fill=1)

    def frame(pno):
        c.setFillColor(BG); c.rect(0, 0, W, H, stroke=0, fill=1)
        c.setFillColor(RED); c.setFont("Helvetica-Bold", 8)
        c.drawString(M, H - M, f"VERIFY HERE ONLY - KEY BOOK - UIC {uic}")
        c.setFillColor(INK); c.setFont("Helvetica-Bold", 19)
        c.drawString(M, H - M - 20, "FINAL VAULT")
        c.setFillColor(INK2); c.setFont("Helvetica-Bold", 8)
        c.drawRightString(W - M, H - M - 20, f"KEY BOOK - UIC {uic}")
        c.setStrokeColor(INK); c.setLineWidth(2.4)
        c.line(M, H - M - 28, W - M, H - M - 28)
        c.setStrokeColor(INK2); c.setLineWidth(1)
        c.line(M, M - 6, W - M, M - 6)
        c.setFont("Helvetica-Bold", 7.2); c.setFillColor(INK2)
        c.drawString(M, M - 16, f"CHAIN BOOK FORGE - UIC {uic}")
        c.drawRightString(W - M, M - 16, f"VAULT {pno} / {npages}")
        y = H - M - 50
        box(M, y - 44, CW, 44, stroke=RED, lw=2.2)
        c.setFillColor(RED); c.setFont("Helvetica-Bold", 11)
        c.drawCentredString(W / 2, y - 18, "! DO NOT OPEN UNTIL ALL MISSIONS ARE DONE !")
        c.setFillColor(INK2); c.setFont("Helvetica", 8.5)
        c.drawCentredString(W / 2, y - 34, "All keys K0 ... Kn are listed - verify only after finishing.")
        return y - 62

    def keys_table(top, row_k):
        """ALL KEYS table: mission | K0 ... K(maxk-1) | seal. Returns y below."""
        cy = top
        miss_w = CW * (0.15 if maxk <= 9 else 0.12)
        seal_w = CW * 0.09
        key_w = (CW - miss_w - seal_w) / maxk
        edges = [M, M + miss_w]
        for _i in range(maxk):
            edges.append(edges[-1] + key_w)
        edges[-1] = W - M - seal_w
        edges.append(W - M)
        c.setFillColor(INK); c.setFont("Helvetica-Bold", 11)
        cy -= 14
        c.drawString(M, cy, f"ALL KEYS - K0 ... K{maxk - 1} for every mission")
        cy -= 8
        c.setFillColor(INK); c.rect(M, cy - 15, CW, 15, stroke=0, fill=1)
        c.setFillColor(BG); hfs = 7.0 if maxk <= 9 else 6.0
        c.setFont("Helvetica-Bold", hfs)
        c.drawString(edges[0] + 4, cy - 10.5, "MISSION")
        for j in range(maxk):
            c.drawCentredString((edges[j + 1] + edges[j + 2]) / 2, cy - 10.5, f"K{j}")
        c.drawString(edges[-2] + 4, cy - 10.5, "SEAL")
        cy -= 15
        fs_k = min(8.6, max(4.6, row_k * 0.66))
        for m in missions:
            c.setStrokeColor(INK2); c.setLineWidth(.7); c.setFillColor(CARD)
            c.rect(M, cy - row_k, CW, row_k, stroke=1, fill=1)
            for x in edges[1:-1]:
                c.line(x, cy - row_k, x, cy)
            ty = cy - row_k + (row_k - fs_k) / 2 + .8
            c.setFillColor(INK); c.setFont("Helvetica-Bold", fs_k)
            c.drawString(edges[0] + 4, ty, f"M {m.get('no', '')}")
            keys = m.get("keys") or []
            for j in range(maxk):
                mid = (edges[j + 1] + edges[j + 2]) / 2
                c.setFont("Helvetica-Bold", fs_k)
                if j < len(keys):
                    c.setFillColor(RED if j == 0 else INK)
                    c.drawCentredString(mid, ty, str(keys[j]))
                else:
                    c.setFillColor(INK2)
                    c.drawCentredString(mid, ty, "-")
            c.setFillColor(RED); c.setFont("Helvetica-Bold", min(9.5, fs_k + .8))
            c.drawCentredString((edges[-2] + edges[-1]) / 2,
                                cy - row_k + (row_k - min(9.5, fs_k + .8)) / 2 + .8,
                                str(m.get("seal", "")))
            cy -= row_k
        return cy

    def seal_table(top, row_s):
        """Seal check table: mission | your sum | true seal | match. Returns y below."""
        cols = [M, M + CW * .24, M + CW * .58, M + CW * .84, W - M]
        cy = top
        c.setFillColor(INK); c.setFont("Helvetica-Bold", 11)
        cy -= 14
        c.drawString(M, cy, "SEAL CHECK - sum of your keys"); cy -= 8
        c.setFillColor(INK); c.rect(M, cy - 15, CW, 15, stroke=0, fill=1)
        c.setFillColor(BG); c.setFont("Helvetica-Bold", 7.4)
        for lbl, x in (("MISSION", cols[0] + 4), ("YOUR SUM", cols[1] + 4),
                       ("TRUE SEAL", cols[2] + 4), ("MATCH", cols[3] + 4)):
            c.drawString(x, cy - 10.5, lbl)
        cy -= 15
        for m in missions:
            c.setStrokeColor(INK2); c.setLineWidth(.8); c.setFillColor(CARD)
            c.rect(M, cy - row_s, CW, row_s, stroke=1, fill=1)
            for x in cols[1:-1]:
                c.line(x, cy - row_s, x, cy)
            fs_m = min(9.5, max(4.8, row_s * .72))
            c.setFillColor(INK); c.setFont("Helvetica-Bold", fs_m)
            c.drawString(cols[0] + 4, cy - row_s + (row_s - fs_m) / 2 + .8, f"Mission {m['no']}")
            bh = max(3.2, min(22.0, row_s - 6))
            by = cy - row_s + (row_s - bh) / 2
            c.setFillColor(BG); c.setStrokeColor(INK2); c.setLineWidth(.8)
            c.rect(cols[1] + 4, by, (cols[2] - cols[1]) * .55, bh, stroke=1, fill=1)
            fs_s = min(13.0, max(4.8, row_s * .72))
            c.setFillColor(RED); c.setFont("Helvetica-Bold", fs_s)
            c.drawString(cols[2] + 4, cy - row_s + (row_s - fs_s) / 2 + 1.0, str(m["seal"]))
            c.setFillColor(BG)
            c.rect(cols[3] + 4, by, 26, bh, stroke=1, fill=1)
            cy -= row_s
        return cy

    def letter_table(top, row_l):
        """Letter check table: mission | last key | subtract | = | value | letter."""
        cols = [M, M + CW * .22, M + CW * .42, M + CW * .60, M + CW * .72, M + CW * .86, W - M]
        cy = top
        c.setFillColor(INK); c.setFont("Helvetica-Bold", 11)
        cy -= 14
        c.drawString(M, cy, "LETTER CHECK - last key minus subtract = letter"); cy -= 8
        c.setFillColor(INK); c.rect(M, cy - 15, CW, 15, stroke=0, fill=1)
        c.setFillColor(BG); c.setFont("Helvetica-Bold", 7.2)
        for lbl, x in (("MISSION", cols[0] + 4), ("LAST KEY", cols[1] + 4),
                       ("SUBTRACT", cols[2] + 4), ("=", cols[3] + 4),
                       ("VALUE", cols[4] + 4), ("LETTER", cols[5] + 4)):
            c.drawString(x, cy - 10.5, lbl)
        cy -= 15
        fs_l = min(9.2, max(4.8, row_l * .62))
        for m in missions:
            c.setStrokeColor(INK2); c.setLineWidth(.7); c.setFillColor(CARD)
            c.rect(M, cy - row_l, CW, row_l, stroke=1, fill=1)
            for x in cols[1:-1]:
                c.line(x, cy - row_l, x, cy)
            ty = cy - row_l + (row_l - fs_l) / 2 + .8
            keys = m.get("keys") or []
            last = keys[-1] if keys else m.get("last", "")
            c.setFillColor(INK); c.setFont("Helvetica-Bold", fs_l)
            c.drawString(cols[0] + 4, ty, f"Mission {m['no']}")
            c.drawString(cols[1] + 4, ty, str(last))
            c.setFillColor(INK2); c.setFont("Helvetica", fs_l)
            c.drawString(cols[2] + 4, ty, f"- {m['letter_offset']}")
            c.drawString(cols[3] + 4, ty, "=")
            c.setFillColor(INK); c.setFont("Helvetica-Bold", fs_l)
            c.drawString(cols[4] + 4, ty, str(m["letter_value"]))
            c.setFillColor(RED); c.setFont("Helvetica-Bold", fs_l + 1.2)
            c.drawString(cols[5] + 4, ty, str(m["letter"]))
            cy -= row_l
        return cy

    def wlayout(bw, gap):
        total = max(1, len(missions))
        per_row = max(1, int((CW + gap) // (bw + gap)))
        rows = max(1, (total + per_row - 1) // per_row)
        return per_row, rows, rows * bw + (rows - 1) * 4

    def word_boxes(top, bw, gap):
        """Secret-word boxes, wrapped + centred per row, mission number inside."""
        per_row, rows, _ = wlayout(bw, gap)
        total = max(1, len(missions))
        for r in range(rows):
            cnt = min(total - r * per_row, per_row)
            w_row = cnt * bw + (cnt - 1) * gap
            x = (W - w_row) / 2
            yb = top - r * (bw + 4) - bw
            for k in range(cnt):
                bx = x + k * (bw + gap)
                box(bx, yb, bw, bw, stroke=INK, lw=2.0, r=4)
                if bw >= 15:
                    c.setFillColor(INK2); c.setFont("Helvetica-Bold", 4.6 if bw < 22 else 5.4)
                    c.drawString(bx + 2, yb + bw - 5.4, missions[r * per_row + k].get("no", ""))
        return top - rows * (bw + 4) + 4

    def word_block(top, bw, gap):
        c.setFillColor(INK); c.setFont("Helvetica-Bold", 11)
        c.drawString(M, top - 9, "SECRET WORD - final answer (one letter per mission)")
        top -= 18
        y = word_boxes(top, bw, gap)
        c.setFillColor(INK2); c.setFont("Helvetica-Oblique", 7.8)
        note = "Secret word = final answer: subtract to get one letter from each mission's last key (A=1 ... Z=26)."
        c.drawString(M, y - 8, _ascii(note))
        return y - 12

    if one:
        top = frame(1)
        avail = top - bottom
        bw, wgap_ = (30.0, 5.0) if n <= 6 else (24.0, 4.0)
        _, _, wtot = wlayout(bw, wgap_)
        word_h = 18 + wtot + 12
        fixed = (14 + 8 + 15) * 3 + 2 * 10 + word_h
        row = min(22.0, max(4.6, (avail - fixed) / max(1, 3 * n)))
        total_h = fixed + 3 * n * row
        cy = top - max(0.0, (avail - total_h) / 2)
        cy = keys_table(cy, row) - 10
        cy = seal_table(cy, row) - 10
        cy = letter_table(cy, row) - 10
        word_block(cy, bw, wgap_)
        c.showPage()
    elif two:
        # page 1 - all keys + seal check
        top = frame(1)
        avail = top - bottom
        fixed = (14 + 8 + 15) * 2 + 10
        row = min(21.0, max(4.6, (avail - fixed) / max(1, 2 * n)))
        total_h = fixed + 2 * n * row
        cy = top - max(0.0, (avail - total_h) / 2)
        cy = keys_table(cy, row) - 10
        seal_table(cy, row)
        c.showPage()
        # page 2 - letter check + secret word
        top = frame(2)
        avail = top - bottom
        bw, wgap_ = (24.0, 5.0) if n <= 30 else (20.0, 4.0)
        _, _, wtot = wlayout(bw, wgap_)
        fixed = (14 + 8 + 15) + 10 + 18 + wtot + 12
        row = min(22.0, max(4.6, (avail - fixed) / max(1, n)))
        total_h = fixed + n * row
        cy = top - max(0.0, (avail - total_h) / 2)
        cy = letter_table(cy, row) - 10
        word_block(cy, bw, wgap_)
        c.showPage()
    else:
        # page 1 - all keys
        top = frame(1)
        avail = top - bottom
        fixed = 14 + 8 + 15
        row = min(18.0, max(4.2, (avail - fixed) / max(1, n)))
        total_h = fixed + n * row
        cy = top - max(0.0, (avail - total_h) / 2)
        keys_table(cy, row)
        c.showPage()
        # page 2 - seal check
        top = frame(2)
        avail = top - bottom
        row = min(24.0, max(4.6, (avail - fixed) / max(1, n)))
        total_h = fixed + n * row
        cy = top - max(0.0, (avail - total_h) / 2)
        seal_table(cy, row)
        c.showPage()
        # page 3 - letter check + secret word
        top = frame(3)
        avail = top - bottom
        bw, wgap_ = (22.0, 4.0)
        _, _, wtot = wlayout(bw, wgap_)
        fixed_l = (14 + 8 + 15) + 10 + 18 + wtot + 12
        row = min(20.0, max(4.2, (avail - fixed_l) / max(1, n)))
        total_h = fixed_l + n * row
        cy = top - max(0.0, (avail - total_h) / 2)
        cy = letter_table(cy, row) - 10
        word_block(cy, bw, wgap_)
        c.showPage()
    c.save()
    return buf.getvalue()
