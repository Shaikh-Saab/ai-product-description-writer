"""Streamlit app: upload a Shopify product export, get SEO product copy back as a ready-to-import CSV."""
import io
import json
import re
from pathlib import Path

import pandas as pd
import requests
import streamlit as st

import writer

HERE = Path(__file__).parent
st.set_page_config(page_title="AI Product Descriptions", page_icon="🛍️", layout="wide")

st.markdown("""<style>
.block-container{padding-top:1.6rem}
.kpi{background:#fff;border-radius:14px;padding:14px 18px;box-shadow:0 1px 4px #0000000f}
.kpi .v{font-size:28px;font-weight:700;color:#be185d}.kpi .l{color:#6b7280;font-size:13px}
.serp{border:1px solid #e5e7eb;border-radius:10px;padding:10px 12px;background:#fff}
.serp .t{color:#1a0dab;font-size:18px}.serp .u{color:#188038;font-size:12px}.serp .d{color:#4d5156;font-size:13px}
.old{background:#f3f4f6;border-radius:10px;padding:10px 12px;color:#6b7280;font-size:14px;min-height:60px}
.new{background:#fff;border-radius:10px;padding:4px 14px;border:1px solid #fbcfe8}
.new table td{padding:2px 12px 2px 0;font-size:13px}
</style>""", unsafe_allow_html=True)

st.title("🛍️ AI Product Description Writer")
st.caption("Shopify export in → SEO descriptions, meta tags and alt text out. "
           "Every material, number and claim is checked against your product data before it is allowed in.")

with st.sidebar:
    st.header("1. Products")
    up = st.file_uploader("Shopify product export (CSV)", type="csv")
    st.caption("Shopify admin → Products → Export → CSV for Excel or plain CSV.")
    st.header("2. Style")
    tone = st.radio("Tone", list(writer.TONES), horizontal=True)
    voice = st.text_input("Store voice (optional)", placeholder="e.g. modern Pakistani women, festive, minimal")
    only_ready = st.checkbox("Export only products that passed all checks", value=True)

df = pd.read_csv(up if up else HERE / "demo" / "products_export.csv", dtype=str, keep_default_na=False)
if not up:
    st.info("Showing the demo store (Noor Apparel, fictional). Upload your own export in the sidebar.")
missing = [c for c in ["Handle", "Title"] if c not in df.columns]
if missing:
    st.error(f"This does not look like a Shopify product export (missing: {', '.join(missing)}).")
    st.stop()

products = writer.load_products(df)
names = [p["title"] for p in products]
pick = st.multiselect("Products to write", names, default=names)
chosen = [p for p in products if p["title"] in pick]

thin = sum(len(re.sub(r"<[^>]+>", " ", p["old_body"]).split()) < 20 for p in products)
c1, c2, c3 = st.columns(3)
c1.markdown(f"<div class='kpi'><div class='v'>{len(products)}</div><div class='l'>products in file</div></div>", unsafe_allow_html=True)
c2.markdown(f"<div class='kpi'><div class='v'>{thin}</div><div class='l'>with thin or no description (&lt; 20 words)</div></div>", unsafe_allow_html=True)
c3.markdown(f"<div class='kpi'><div class='v'>{sum(not str(r).strip() for r in df.get('SEO Description', pd.Series(['']*len(df)))[df['Title'] != ''])}</div>"
            "<div class='l'>missing a meta description</div></div>", unsafe_allow_html=True)
st.write("")

@st.cache_data(ttl=60)
def model_online() -> bool:
    try:
        return requests.get(writer.OLLAMA.replace("/api/chat", "/api/tags"), timeout=2).ok
    except requests.RequestException:
        return False


online = model_online()
if not online:
    st.warning("Live demo mode: the AI model runs locally, so here you see results it produced for the demo store "
               "(same code, same checks). Run the app on your own PC with Ollama to write your own products.")

key = (up.name if up else "demo", tone, voice, tuple(pick))
if st.button(f"✨ Write {len(chosen)} descriptions", type="primary", disabled=not chosen or (not online and up is not None)):
    if not online:
        saved = json.loads((HERE / "demo" / "demo_results.json").read_text(encoding="utf-8"))[tone]
        st.session_state.results = [r for r in saved if r["title"] in pick]
        st.session_state.key = key
        st.rerun()
    bar, results = st.progress(0.0, "Starting…"), []
    for i, p in enumerate(chosen, 1):
        bar.progress((i - 1) / len(chosen), f"Writing {p['title']} ({i}/{len(chosen)})")
        results.append(writer.write_product(p, tone, voice))
    bar.empty()
    st.session_state.results, st.session_state.key = results, key

results = st.session_state.get("results") if st.session_state.get("key") == key else None
if not results:
    st.stop()

ready = [r for r in results if r["status"] == "Ready"]
review = [r for r in results if r["status"] != "Ready"]
added = sum(r.get("new_words", 0) - r.get("old_words", 0) for r in ready)
c1, c2, c3 = st.columns(3)
c1.markdown(f"<div class='kpi'><div class='v'>{len(ready)}/{len(results)}</div><div class='l'>ready to import</div></div>", unsafe_allow_html=True)
c2.markdown(f"<div class='kpi'><div class='v'>{len(review)}</div><div class='l'>held for review (unsupported detail)</div></div>", unsafe_allow_html=True)
c3.markdown(f"<div class='kpi'><div class='v'>+{added:,}</div><div class='l'>words of product copy added</div></div>", unsafe_allow_html=True)

out = writer.apply_to_export(df, results, only_ready=only_ready)
d1, d2 = st.columns(2)
d1.download_button("⬇️ Download Shopify import CSV", out.to_csv(index=False).encode("utf-8"),
                   "products_import.csv", "text/csv", type="primary", use_container_width=True)
d2.download_button("⬇️ Download review report (HTML)", writer.report_html(results).encode("utf-8"),
                   "report.html", "text/html", use_container_width=True)

by_handle = {p["handle"]: p for p in products}
for r in results:
    icon = {"Ready": "✅", "Review": "⚠️"}.get(r["status"], "❌")
    with st.expander(f"{icon} {r['title']} — {r['status']}" + (f" · {r['notes']}" if r.get("notes") else ""),
                     expanded=r is results[0] or r["status"] != "Ready"):
        if r["status"] == "Failed":
            st.error(r["notes"])
            continue
        left, right = st.columns([1, 1.4])
        with left:
            st.markdown("**Before**")
            old = re.sub(r"<[^>]+>", " ", by_handle[r["handle"]]["old_body"]).strip() or "(empty)"
            st.markdown(f"<div class='old'>{old}</div>", unsafe_allow_html=True)
            st.markdown("**Google preview**")
            st.markdown(f"<div class='serp'><div class='u'>yourstore.com › products › {r['handle']}</div>"
                        f"<div class='t'>{r['seo_title']}</div><div class='d'>{r['meta_description']}</div></div>",
                        unsafe_allow_html=True)
            st.caption(f"Title {len(r['seo_title'])}/{writer.SEO_TITLE_MAX} chars · "
                       f"meta {len(r['meta_description'])}/{writer.META_MAX} chars · alt: {r['image_alt']}")
        with right:
            st.markdown("**After**")
            st.markdown(f"<div class='new'>{r['body_html']}</div>", unsafe_allow_html=True)
