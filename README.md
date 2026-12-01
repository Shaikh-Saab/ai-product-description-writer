# AI Product Description Writer for Shopify

**▶ Live demo:** [shaikhsaab-shopify-copywriter.streamlit.app](https://shaikhsaab-shopify-copywriter.streamlit.app). Runs in your browser with demo data, no install needed.

Upload a Shopify product export and get back **SEO product descriptions, meta titles, meta descriptions and image alt text** as a file you can import straight back into Shopify.

Most small clothing stores have product pages that say "3 pc lawn suit" or nothing at all. That hurts Google rankings and conversions. This tool rewrites the whole catalogue in minutes, and it **won't invent details**: every fabric, number and quality claim in the copy is checked in code against your product data.

![Report](docs/report.png)

## What you get per product
- A catchy headline, a 2-sentence intro and 3-5 benefit bullets, in the tone you pick (Elegant, Friendly or Bold).
- A **details table** (fabric, pieces, colour, sizes) built straight from your tags and variants. The AI never touches it.
- An SEO title of 60 characters or less, a meta description of 110-160 characters, and image alt text.
- A Google search preview, plus before/after word counts.

## How it stays accurate
The AI writes the copy and code checks it:

| Check (in code) | What happens |
|---|---|
| A fabric or material that is not in the product data, e.g. "silk" on a lawn suit | Rejected. The AI rewrites once with feedback. If it still fails, the product is held for **Review**. |
| A claim like "100%", "luxurious", "handmade", "free delivery" or "premium" without data behind it | Same as above |
| A number that is not in the product data (metres, pieces, ages) | Same as above |
| SEO title too long or missing the product name | Rebuilt from the title and brand |
| Meta description too long | Shortened to whole sentences, never ending mid-sentence on "for…" |

In the demo run, **9 of 10 products** were ready to import. One was held because the AI kept calling a velvet shawl "luxurious". Two drafts were caught inventing a detail and were rewritten automatically.

## Run it
```bash
pip install -r requirements.txt
ollama pull gemma3:4b          # free local model; easy to swap for OpenAI or Claude
python make_demo_csv.py        # demo export for a fictional store
streamlit run app.py           # upload UI with before/after and Google preview
# or headless:
python writer.py demo/products_export.csv --tone Friendly
```
Outputs: `output/products_import.csv` (Shopify import file), `output/report.html` and `output/summary.csv`.

**Import into Shopify:** Products → Import → upload `products_import.csv` → tick "Overwrite products with matching handles". Only products that passed every check are changed.

## Files
| File | Purpose |
|---|---|
| `writer.py` | Reads the export, prompts the AI with JSON-schema output, runs the checks, builds the HTML and the Shopify file |
| `app.py` | Streamlit UI: upload, tone, product picker, KPIs, before/after, Google preview, downloads |
| `make_demo_csv.py` | 10-product demo export with variants (fictional store "Noor Apparel") |

Works with any Shopify product export. Tags written as `fabric:lawn` or `colour:pink` become the details table automatically.

---
Built by [Mudassir](https://github.com/Shaikh-Saab). Want this run on your store's catalogue? [Message me on LinkedIn](https://www.linkedin.com/in/muhammad-mudassir-0b44a4337).
