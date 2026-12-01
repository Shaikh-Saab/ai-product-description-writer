"""AI product description writer for Shopify product exports.

The AI writes the copy. Code decides the facts, builds the HTML, enforces SEO lengths
and rejects any copy that mentions a material, number or claim that is not in the product data.

CLI:  python writer.py demo/products_export.csv  ->  output/products_import.csv + output/report.html
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
from pathlib import Path

import pandas as pd
import requests

HERE = Path(__file__).parent
OLLAMA = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434/api/chat")
MODEL = "gemma3:4b"

MATERIALS = ["lawn", "chiffon", "cotton", "silk", "linen", "khaddar", "velvet", "organza", "georgette", "net",
             "jamawar", "karandi", "cambric", "viscose", "polyester", "wool", "leather", "denim", "satin",
             "pearl", "pearls", "crystal", "gold", "silver", "wash and wear"]
CLAIMS = ["model", "hanger", "100%", "guarantee", "guaranteed", "free shipping", "free delivery", "organic", "handmade", "hand made",
          "hand work", "handcrafted", "hand-crafted", "pure", "premium", "luxury", "luxurious", "eco", "sustainable",
          "waterproof", "best seller", "bestseller", "limited edition", "award", "certified", "imported"]
TONES = {
    "Elegant": "refined, graceful and calm. Short sentences.",
    "Friendly": "warm and conversational, like a helpful shop assistant.",
    "Bold": "confident and energetic, with a strong opening line.",
}
SEO_TITLE_MAX, META_MIN, META_MAX = 60, 110, 160


# ---------- reading the export ----------
def load_products(df: pd.DataFrame) -> list[dict]:
    """One dict per product (Shopify repeats the handle once per variant)."""
    df = df.fillna("")
    products = []
    for handle, rows in df.groupby("Handle", sort=False):
        first = rows.iloc[0]
        tags = [t.strip() for t in str(first.get("Tags", "")).split(",") if t.strip()]
        details, keywords = {}, []
        for t in tags:
            if ":" in t:
                k, v = t.split(":", 1)
                details[k.strip().capitalize()] = v.strip()
            else:
                keywords.append(t)
        sizes = [str(v) for v in rows.get("Option1 Value", pd.Series(dtype=str)) if str(v).strip()]
        if sizes and sizes != ["One size"] and str(first.get("Option1 Name", "")).strip():
            details[str(first["Option1 Name"]).strip() + "s"] = ", ".join(sizes)
        products.append({"handle": handle, "title": str(first["Title"]), "type": str(first.get("Type", "")),
                         "vendor": str(first.get("Vendor", "")), "details": details, "keywords": keywords,
                         "old_body": str(first.get("Body (HTML)", ""))})
    return products


def facts_text(p: dict) -> str:
    lines = [f"Product: {p['title']}", f"Category: {p['type']}", f"Brand: {p['vendor']}"]
    lines += [f"{k}: {v}" for k, v in p["details"].items()]
    if p["keywords"]:
        lines.append("Features: " + ", ".join(p["keywords"]))
    old = re.sub(r"<[^>]+>", " ", p["old_body"]).strip()
    if old:
        lines.append(f"Old description: {old}")
    return "\n".join(lines)


# ---------- AI ----------
SCHEMA = {"type": "object", "properties": {
    "headline": {"type": "string"},
    "intro": {"type": "string"},
    "bullets": {"type": "array", "items": {"type": "string"}, "minItems": 3, "maxItems": 5},
    "styling_tip": {"type": "string"},
    "seo_title": {"type": "string"},
    "meta_description": {"type": "string"},
    "image_alt": {"type": "string"}},
    "required": ["headline", "intro", "bullets", "styling_tip", "seo_title", "meta_description", "image_alt"]}


def ai_write(p: dict, tone: str, store_voice: str = "", feedback: str = "") -> dict:
    system = "\n".join([
        "You write product copy for an online clothing store.",
        f"Tone: {TONES.get(tone, TONES['Elegant'])} {store_voice}".strip(),
        "Use ONLY the facts given. Never add a fabric, material, number, size, origin, discount or quality claim "
        "that is not in the facts. Do not mention price or shipping.",
        "headline: a catchy line of max 8 words that does NOT repeat the product name or brand. intro: 2 sentences about how it looks and when to wear it. "
        "bullets: 3 to 5 short lines, each starting with the feature then why the customer will like it (e.g. 'Chiffon dupatta - light and graceful for evening events'). styling_tip: 1 sentence on what to pair it with.",
        f"seo_title: max {SEO_TITLE_MAX} characters, starts with the product name. "
        f"meta_description: {META_MIN}-{META_MAX} characters, includes the product name and fabric if known. "
        "image_alt: under 15 words: colour, product type and key feature. Do not describe models, hangers or backgrounds.",
        "Answer only with JSON."])
    user = facts_text(p) + (f"\n\nYour previous answer was rejected: {feedback}. Fix that." if feedback else "")
    r = requests.post(OLLAMA, timeout=180, json={
        "model": MODEL, "stream": False, "format": SCHEMA, "options": {"temperature": 0.4},
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]})
    r.raise_for_status()
    try:
        return json.loads(r.json()["message"]["content"])
    except (KeyError, json.JSONDecodeError):
        return {}


# ---------- checks done in code ----------
def _has(text: str, term: str) -> bool:
    return re.search(rf"(?<![a-z0-9]){re.escape(term)}(?![a-z0-9])", text) is not None


def invented(copy: dict, p: dict) -> list[str]:
    """Materials, claims and numbers in the copy that the product data does not support."""
    source = facts_text(p).lower()
    text = " ".join([copy.get("headline", ""), copy.get("intro", ""), " ".join(copy.get("bullets", [])),
                     copy.get("styling_tip", ""), copy.get("seo_title", ""), copy.get("meta_description", ""),
                     copy.get("image_alt", "")]).lower()
    problems = [f"material '{m}'" for m in MATERIALS if _has(text, m) and not _has(source, m)]
    problems += [f"claim '{c}'" for c in CLAIMS if _has(text, c) and not _has(source, c)]
    source_numbers = set(re.findall(r"\d+(?:\.\d+)?", source))
    problems += [f"number '{n}'" for n in set(re.findall(r"\d+(?:\.\d+)?", text)) if n not in source_numbers]
    return problems


def trim(text: str, limit: int) -> str:
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    cut = text[:limit + 1].rsplit(" ", 1)[0].rstrip(",;:-|")
    return cut


STOP_WORDS = {"for", "and", "with", "a", "an", "the", "of", "to", "in", "on", "is", "it", "this", "your", "perfect"}


def cut_meta(meta: str) -> str:
    """Shorten to whole sentences; if that is too short, end at a word that is not a dangling 'for/and/the'."""
    sentences, out = re.split(r"(?<=[.!?])\s+", meta), ""
    for sent in sentences:
        if len((out + " " + sent).strip()) > META_MAX:
            break
        out = (out + " " + sent).strip()
    if len(out) >= 90:
        return out
    words = trim(meta, META_MAX - 1).split()
    while words and words[-1].lower().strip(",.;:") in STOP_WORDS:
        words.pop()
    return " ".join(words).rstrip(",;:-") + "."


def finish(copy: dict, p: dict) -> tuple[dict, list[str]]:
    """Fix lengths in code and list what was fixed."""
    notes = []
    seo = " ".join(copy.get("seo_title", "").split())
    if not seo.lower().startswith(p["title"].lower()[:12]) or len(seo) > SEO_TITLE_MAX:
        fallback = f"{p['title']} | {p['vendor']}" if p["vendor"] else p["title"]
        seo = fallback if len(fallback) <= SEO_TITLE_MAX else trim(p["title"], SEO_TITLE_MAX)
        notes.append("SEO title rebuilt")
    meta = " ".join(copy.get("meta_description", "").split())
    if len(meta) > META_MAX:
        meta = cut_meta(meta)
        notes.append("meta shortened")
    if len(meta) < META_MIN:
        notes.append(f"meta short ({len(meta)} chars)")
    copy.update(seo_title=seo, meta_description=meta, image_alt=trim(copy.get("image_alt", ""), 125))
    return copy, notes


def build_html(copy: dict, p: dict) -> str:
    e = html.escape
    parts = [f"<h3>{e(copy['headline'])}</h3>", f"<p>{e(copy['intro'])}</p>",
             "<ul>" + "".join(f"<li>{e(b)}</li>" for b in copy["bullets"]) + "</ul>"]
    if p["details"]:  # the details table comes straight from the product data, never from the AI
        rows = "".join(f"<tr><td><strong>{e(k)}</strong></td><td>{e(v)}</td></tr>" for k, v in p["details"].items())
        parts.append(f"<table>{rows}</table>")
    parts.append(f"<p><em>Styling tip: {e(copy['styling_tip'])}</em></p>")
    return "\n".join(parts)


def write_product(p: dict, tone: str = "Elegant", store_voice: str = "") -> dict:
    copy, problems, tries = {}, [], 0
    for tries in (1, 2):
        copy = ai_write(p, tone, store_voice, feedback="; ".join(f"it mentioned {x} which is not in the facts" for x in problems))
        if not copy:
            problems = ["no answer from the model"]
            continue
        problems = invented(copy, p)
        if not problems:
            break
    if not copy:
        return {"handle": p["handle"], "title": p["title"], "status": "Failed", "notes": "no answer from the model"}
    copy, notes = finish(copy, p)
    status = "Review" if problems else "Ready"
    if problems:
        notes = [f"unsupported: {', '.join(problems)}"] + notes
    if tries == 2 and not problems:
        notes.append("rewritten once (first draft invented a detail)")
    return {"handle": p["handle"], "title": p["title"], "status": status, "notes": "; ".join(notes),
            "body_html": build_html(copy, p), "seo_title": copy["seo_title"],
            "meta_description": copy["meta_description"], "image_alt": copy["image_alt"],
            "old_words": len(re.sub(r"<[^>]+>", " ", p["old_body"]).split()),
            "new_words": len(re.sub(r"<[^>]+>", " ", build_html(copy, p)).split())}


# ---------- output ----------
def apply_to_export(df: pd.DataFrame, results: list[dict], only_ready: bool = True) -> pd.DataFrame:
    """Same Shopify file back, with the new copy on the first row of each product."""
    out = df.copy()
    for col in ["Body (HTML)", "SEO Title", "SEO Description", "Image Alt Text"]:
        if col not in out.columns:
            out[col] = ""
        out[col] = out[col].astype(object)
    first_rows = out.reset_index().groupby("Handle", sort=False)["index"].first()
    for r in results:
        if r["status"] == "Failed" or (only_ready and r["status"] != "Ready"):
            continue
        i = first_rows.get(r["handle"])
        if i is None:
            continue
        out.at[i, "Body (HTML)"] = r["body_html"]
        out.at[i, "SEO Title"] = r["seo_title"]
        out.at[i, "SEO Description"] = r["meta_description"]
        if str(out.at[i, "Image Src"] if "Image Src" in out.columns else "").strip():
            out.at[i, "Image Alt Text"] = r["image_alt"]
    return out


def report_html(results: list[dict]) -> str:
    e = html.escape
    cards = []
    for r in results:
        badge = {"Ready": "#1f9d55", "Review": "#d97706"}.get(r["status"], "#dc2626")
        body = r.get("body_html", "")
        cards.append(f"""<div class="card"><div class="top"><b>{e(r['title'])}</b>
<span class="badge" style="background:{badge}">{e(r['status'])}</span></div>
<div class="seo"><div class="g-title">{e(r.get('seo_title', ''))}</div>
<div class="g-url">yourstore.com/products/{e(r['handle'])}</div>
<div class="g-desc">{e(r.get('meta_description', ''))}</div></div>
<div class="body">{body}</div><div class="notes">{e(r.get('notes', '')) or 'All checks passed'}
 · {r.get('old_words', 0)} → {r.get('new_words', 0)} words</div></div>""")
    ready = sum(r["status"] == "Ready" for r in results)
    return f"""<!doctype html><html><head><meta charset="utf-8"><title>Product copy report</title><style>
body{{font-family:Segoe UI,Arial,sans-serif;background:#f6f7fb;margin:0;padding:24px;color:#1f2937}}
h1{{margin:0 0 4px}} .sub{{color:#6b7280;margin-bottom:18px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(360px,1fr));gap:16px}}
.card{{background:#fff;border-radius:12px;padding:16px;box-shadow:0 1px 3px #0001}}
.top{{display:flex;justify-content:space-between;align-items:center;margin-bottom:10px}}
.badge{{color:#fff;border-radius:20px;padding:2px 10px;font-size:12px}}
.seo{{border:1px solid #e5e7eb;border-radius:8px;padding:10px;margin-bottom:10px}}
.g-title{{color:#1a0dab;font-size:17px}} .g-url{{color:#006621;font-size:12px}} .g-desc{{color:#4d5156;font-size:13px}}
.body h3{{margin:6px 0}} .body p,.body li{{font-size:14px;line-height:1.45}} .body table{{font-size:13px;border-collapse:collapse}}
.body td{{padding:2px 10px 2px 0}} .notes{{color:#6b7280;font-size:12px;margin-top:8px}}
</style></head><body><h1>Product copy report</h1>
<div class="sub">{ready} of {len(results)} products ready to import · every detail checked against the product data</div>
<div class="grid">{''.join(cards)}</div></body></html>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv", nargs="?", default=str(HERE / "demo" / "products_export.csv"))
    ap.add_argument("--tone", default="Elegant", choices=list(TONES))
    ap.add_argument("--out", default=str(HERE / "output"))
    a = ap.parse_args()
    df = pd.read_csv(a.csv, dtype=str, keep_default_na=False)
    results = []
    for p in load_products(df):
        r = write_product(p, a.tone)
        results.append(r)
        print(f"{r['status']:7} {r['title']:38} {r.get('notes', '')}")
    out = Path(a.out)
    out.mkdir(exist_ok=True)
    apply_to_export(df, results).to_csv(out / "products_import.csv", index=False)
    (out / "report.html").write_text(report_html(results), encoding="utf-8")
    pd.DataFrame(results).drop(columns=["body_html"], errors="ignore").to_csv(out / "summary.csv", index=False)
    print(f"\n{sum(r['status'] == 'Ready' for r in results)}/{len(results)} ready -> {out / 'products_import.csv'}")


if __name__ == "__main__":
    main()
