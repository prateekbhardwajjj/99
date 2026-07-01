import os
import subprocess
from PIL import Image
from psd_tools import PSDImage
import fitz  

# === CONFIGURATION ===
INPUT_FOLDER = "test5"
OUTPUT_FOLDER = "testpdf"
PDF_RESOLUTION = 300.0
BLEED_MM = 3  # 3mm bleed on all sides
SRGB_PROFILE = "assets/sRGB2014.icc"
CMYK_PROFILE = "assets/TIC200_WANIFRA_NP26.icc"


def mm_to_points(mm):
    return mm * 72 / 25.4

def export_png_from_psd(psd_path, output_png_path, dpi):
    psd = PSDImage.open(psd_path)
    rgb_image = psd.composite().convert('RGB')
    rgb_image.save(output_png_path, 'PNG', dpi=(dpi, dpi))
    return rgb_image.size

def convert_to_cmyk_pdf(png_path, pdf_path):
    subprocess.run([
        "magick", png_path,
        "-profile", SRGB_PROFILE,
        "-profile", CMYK_PROFILE,
        pdf_path
    ], check=True)

def add_bleed_metadata(pdf_path, bleed_mm):
    bleed_pt = mm_to_points(bleed_mm)
    doc = fitz.open(pdf_path)
    page = doc[0]
    media_box = page.rect

    trim_box = fitz.Rect(
        media_box.x0 + bleed_pt,
        media_box.y0 + bleed_pt,
        media_box.x1 - bleed_pt,
        media_box.y1 - bleed_pt
    )

    page.set_mediabox(media_box)
    page.set_bleedbox(media_box)
    page.set_trimbox(trim_box)

 
    temp_path = pdf_path.replace(".pdf", "_temp.pdf")
    doc.save(temp_path)
    doc.close()
    os.replace(temp_path, pdf_path)  

    print(f" Final PDF saved with bleed metadata: {pdf_path}")







if __name__ == "__main__":
    os.makedirs(OUTPUT_FOLDER, exist_ok=True)

    for filename in os.listdir(INPUT_FOLDER):
        if not filename.lower().endswith('.psd'):
            continue

        base_name = os.path.splitext(filename)[0]
        input_psd_path = os.path.join(INPUT_FOLDER, filename)
        intermediate_png_path = os.path.join(OUTPUT_FOLDER, f"{base_name}_bleed.png")
        final_pdf_path = os.path.join(OUTPUT_FOLDER, f"{base_name}(cmyk220).pdf")

        print(f"\n--- Processing: {filename} ---")

        if not os.path.exists(input_psd_path):
            print(f" PSD file not found: {input_psd_path}")
            continue

        print(" Step 1: Exporting PSD to PNG...")
        export_png_from_psd(input_psd_path, intermediate_png_path, PDF_RESOLUTION)

        print(" Step 2: Converting PNG to CMYK PDF...")
        convert_to_cmyk_pdf(intermediate_png_path, final_pdf_path)

        print(" Step 3: Adding bleed + trim metadata...")
        add_bleed_metadata(final_pdf_path, BLEED_MM)

        # Clean up temporary PNG
        if os.path.exists(intermediate_png_path):
            os.remove(intermediate_png_path)
