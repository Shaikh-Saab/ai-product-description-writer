"""Builds demo/products_export.csv: a Shopify product export for a fictional store with thin descriptions."""
import csv
from pathlib import Path

COLS = ["Handle", "Title", "Body (HTML)", "Vendor", "Type", "Tags", "Published",
        "Option1 Name", "Option1 Value", "Variant SKU", "Variant Price", "Variant Compare At Price",
        "Image Src", "Image Alt Text", "SEO Title", "SEO Description", "Status"]

# handle, title, old body, type, tags, sizes, price, compare_at
PRODUCTS = [
    ("rose-lawn-3pc", "Rose Garden Lawn 3 Piece", "<p>3 pc lawn suit</p>", "Unstitched",
     "fabric:lawn, pieces:3, dupatta:chiffon, embroidered, summer, colour:pink", ["One size"], 4990, 5990),
    ("midnight-khaddar-2pc", "Midnight Khaddar 2 Piece", "", "Unstitched",
     "fabric:khaddar, pieces:2, winter, colour:navy blue, printed", ["One size"], 3790, None),
    ("ivory-chiffon-formal", "Ivory Chiffon Formal", "<p>Formal dress</p>", "Formal",
     "fabric:chiffon, embroidered, hand work, wedding, colour:ivory, lining included", ["S", "M", "L"], 18500, None),
    ("basic-cotton-kurta-black", "Basic Cotton Kurta - Black", "<p>kurta</p>", "Ready to Wear",
     "fabric:cotton, everyday, colour:black, straight cut", ["XS", "S", "M", "L", "XL"], 2490, 2990),
    ("sunset-printed-shirt", "Sunset Printed Shirt", "", "Ready to Wear",
     "fabric:linen, printed, colour:orange, summer, 1 piece", ["S", "M", "L"], 2990, None),
    ("emerald-velvet-shawl", "Emerald Velvet Shawl", "<p>shawl</p>", "Accessories",
     "fabric:velvet, winter, colour:emerald green, embroidered border", ["One size"], 6500, None),
    ("kids-eid-frock-pink", "Kids Eid Frock - Pink", "<p>frock for girls</p>", "Kids",
     "fabric:cotton silk, eid, age:3-8 years, colour:pink, embroidered", ["3-4Y", "5-6Y", "7-8Y"], 3290, None),
    ("men-wash-wear-grey", "Men's Wash & Wear Suit - Grey", "", "Men",
     "fabric:wash and wear, pieces:2, unstitched, colour:grey, 4.5 metres", ["One size"], 3150, None),
    ("block-print-dupatta", "Block Print Dupatta", "<p>dupatta</p>", "Accessories",
     "fabric:cotton, block print, colour:mustard, 2.5 metres", ["One size"], 1450, None),
    ("pearl-clutch-bag", "Pearl Clutch Bag", "<p>clutch</p>", "Accessories",
     "material:faux pearls, wedding, colour:white, chain strap included", ["One size"], 3990, 4990),
]


def main():
    out = Path(__file__).parent / "demo" / "products_export.csv"
    out.parent.mkdir(exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        for handle, title, body, ptype, tags, sizes, price, compare in PRODUCTS:
            for i, size in enumerate(sizes):
                row = {c: "" for c in COLS}
                row.update({"Handle": handle, "Option1 Value": size, "Variant SKU": f"{handle[:10].upper()}-{i+1}",
                            "Variant Price": price, "Variant Compare At Price": compare or ""})
                if i == 0:  # Shopify puts product fields only on the first row of each handle
                    row.update({"Title": title, "Body (HTML)": body, "Vendor": "Noor Apparel", "Type": ptype,
                                "Tags": tags, "Published": "TRUE", "Option1 Name": "Size", "Status": "active",
                                "Image Src": f"https://example.com/images/{handle}.jpg", "Image Alt Text": ""})
                w.writerow(row)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
