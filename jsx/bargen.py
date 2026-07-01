import os
import pandas as pd
import treepoem

# === CONFIGURATION ===
EXCEL_PATH = "inpng.xlsx"  # Replace with your Excel file path
OUTPUT_DIR = "inputpngs2"

# === SETUP ===
os.makedirs(OUTPUT_DIR, exist_ok=True)

# === READ EXCEL ===
df = pd.read_excel(EXCEL_PATH, dtype=str)  # Ensure ISBNs are read as strings
required_columns = {"file", "isbn"}
if not required_columns.issubset(df.columns):
    raise ValueError(f"Excel must contain columns: {required_columns}")

# === GENERATE BARCODES ===
for index, row in df.iterrows():
    file_name = row["file"].strip()
    isbn = row["isbn"].strip()

    if len(isbn) not in [12, 13] or not isbn.isdigit():
        print(f"Skipping invalid ISBN at row {index + 2}: '{isbn}'")
        continue

    try:
        barcode = treepoem.generate_barcode(
            barcode_type="ean13",
            data=isbn[:12],  # Only first 12 digits, checksum auto-added
            options={
                "includetext": True,
                "guardwhitespace": True,
                "textsize": 10,
            },
            scale=4
        )
        output_path = os.path.join(OUTPUT_DIR, f"{file_name}.png")
        barcode.save(output_path)
        print(f"Saved: {output_path}")
    except Exception as e:
        print(f"Failed to generate barcode for {file_name} - ISBN {isbn}: {e}")

