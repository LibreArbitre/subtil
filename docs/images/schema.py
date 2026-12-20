"""Schéma de la chaîne de Subtil en SVG, aux couleurs de l'interface : python docs/images/schema.py docs/images"""

import sys
from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(sys.argv[1])
BG, PANEL, PANEL_LINE = "#121417", "#1b1e23", "#2c3037"
BOX, BOX_LINE, TEXT, MUTED, ACCENT, ARROW = "#23262c", "#3a3f47", "#e9eaec", "#9aa0a8", "#f3c74f", "#7b828c"
FONT = "system-ui, -apple-system, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif"
W, H, BW, BH, GAP, X0 = 900, 306, 148, 68, 30, 20
col = lambda i: X0 + i * (BW + GAP)  # noqa: E731

TEXTS = {
    "en": {
        "gpu": "On your NVIDIA card",
        "llm": "Text model of your choice, only if you allow it",
        "row1": [(".mkv", "your file"), ("Original track", "never a dub"), ("Voice separation", "MelBand RoFormer"),
                 ("Speech recognition", "Qwen3-ASR or Whisper"), ("Cues", "timed on shots")],
        "row2": [("Film brief", "characters, glossary"), ("Translation", "+ condensation"), (".srt files", "next to the film")],
        "direct": "original only",
    },
    "fr": {
        "gpu": "Sur votre carte NVIDIA",
        "llm": "Modèle de texte de votre choix, si vous l'autorisez",
        "row1": [(".mkv", "votre fichier"), ("Piste de la VO", "jamais un doublage"), ("Voix isolées", "MelBand RoFormer"),
                 ("Reconnaissance", "Qwen3-ASR ou Whisper"), ("Sous-titres", "calés sur les plans")],
        "row2": [("Fiche du film", "personnages, tu/vous"), ("Traduction", "+ condensation"), ("Fichiers .srt", "à côté du film")],
        "direct": "VO seule",
    },
}


def box(x, y, title, sub, line=BOX_LINE):
    cx = x + BW / 2
    return (f'<rect x="{x}" y="{y}" width="{BW}" height="{BH}" rx="8" fill="{BOX}" stroke="{line}"/>'
            f'<text x="{cx}" y="{y + 30}" text-anchor="middle" font-size="14" font-weight="600" fill="{TEXT}">{escape(title)}</text>'
            f'<text x="{cx}" y="{y + 50}" text-anchor="middle" font-size="12" fill="{MUTED}">{escape(sub)}</text>')


def arrow(points):
    d = " ".join(("M" if i == 0 else "L") + f"{x},{y}" for i, (x, y) in enumerate(points))
    return f'<path d="{d}" fill="none" stroke="{ARROW}" stroke-width="1.5" marker-end="url(#head)"/>'


def svg(t):
    y1, y2 = 52, 182
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="{FONT}">',
        f'<defs><marker id="head" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">'
        f'<path d="M0,0 L10,5 L0,10 z" fill="{ARROW}"/></marker></defs>',
        f'<rect width="{W}" height="{H}" rx="12" fill="{BG}"/>',
        f'<rect x="10" y="12" width="{W - 20}" height="128" rx="10" fill="{PANEL}" stroke="{PANEL_LINE}"/>',
        f'<text x="{X0 + 6}" y="36" font-size="13" fill="{MUTED}">{escape(t["gpu"])}</text>',
        f'<rect x="{col(2) - 12}" y="170" width="{2 * BW + GAP + 24}" height="124" rx="10" fill="#2a2617" stroke="#5c5226"/>',
        f'<text x="{col(2)}" y="284" font-size="13" fill="{ACCENT}">{escape(t["llm"])}</text>',
    ]
    for i, (title, sub) in enumerate(t["row1"]):
        parts.append(box(col(i), y1, title, sub))
        if i:
            parts.append(arrow([(col(i - 1) + BW, y1 + BH / 2), (col(i) - 2, y1 + BH / 2)]))
    for i, (title, sub) in enumerate(t["row2"]):
        parts.append(box(col(i + 2), y2, title, sub, line="#8a7630" if i < 2 else BOX_LINE))
        if i:
            parts.append(arrow([(col(i + 1) + BW, y2 + BH / 2), (col(i + 2) - 2, y2 + BH / 2)]))
    cues, out = col(4), col(4) + BW / 2
    parts.append(arrow([(cues + 28, y1 + BH), (cues + 28, 152), (col(2) + BW / 2, 152), (col(2) + BW / 2, y2 - 2)]))
    parts.append(arrow([(out + 30, y1 + BH), (out + 30, y2 - 2)]))
    parts.append(f'<text x="{out + 22}" y="168" text-anchor="end" font-size="11" fill="{MUTED}">{escape(t["direct"])}</text>')
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


for language, t in TEXTS.items():
    (OUT / f"schema-{language}.svg").write_text(svg(t), encoding="utf-8")
print("ok")
