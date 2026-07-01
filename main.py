# main.py

import os
import pandas as pd
import config
import psd_utils
import content_generator

from psd_tools import PSDImage
from psd_tools.api.layers import Group, PixelLayer
from psd_tools.constants import ColorMode
from PIL import Image, ImageDraw
from psd_utils import find_summary_text_layer, sample_color_from_rendered_layer
from content_generator import gen_double9_text
import shutil


def process_psd(psd_config):
    """Main function to run the entire PSD processing workflow for a single file."""

    input_psd_filename = str(psd_config['psd_filename'])
    input_psd_path = os.path.join(config.INPUT_PSD_DIR, input_psd_filename)
    output_psd_path = os.path.join(config.OUTPUT_PSD_DIR, input_psd_filename)

    print(f"\n----- Processing: {input_psd_filename} -----")

    try:
        isbn_data = str(psd_config['isbn_data'])
        price_text = str(psd_config['price_text'])
        code_price_text = str(psd_config['code_price_text'])
        
        if not price_text.startswith('$'):
            price_text = f'${price_text}'
        code_price_text = code_price_text.zfill(7)

        psd = PSDImage.open(input_psd_path)
        
        
        # === Find summary text layer and extract its color ===
        summary_layer = find_summary_text_layer(psd)
        summary_rgb = None

        if summary_layer:
            summary_rgb = sample_color_from_rendered_layer(summary_layer)
            print(f"Using summary RGB color: {summary_rgb}")
        else:
            print("No summary layer found. Will not update URL color.")
        
        
        

        if psd.color_mode == ColorMode.CMYK:
            # Define the destination path in the new 'skipped' folder
            skipped_file_destination = os.path.join(config.CMYK_DIR, input_psd_filename)

            # Move the file from the input directory to the skipped directory
            shutil.move(input_psd_path, skipped_file_destination)

            print(f"Warning: Skipped '{input_psd_filename}' (CMYK mode) and moved it to '{config.CMYK_DIR}'.")
            return
        
        if psd.color_mode != ColorMode.RGB:
            print(f"Warning: File '{input_psd_filename}' is not in RGB mode. Colors might not be processed as expected.")
            
            

        psd_tree = psd_utils.Node(psd)
        master_psd = PSDImage.open(config.MASTER_PSD_PATH)

        barcode_group_layer = psd_utils.find_parent_group(master_psd)
        if not barcode_group_layer:
            raise ValueError("Could not find the target barcode group in the master PSD.")

        vector_bbox, price_bbox, code_price_bbox, url_bbox, double9_bbox = psd_utils.find_placeholders(barcode_group_layer)
        if not all([vector_bbox, price_bbox, code_price_bbox]):
            raise ValueError("Failed to find all required placeholders in the master file.")
        
      
      
      
      
      
      
      
      
      
      
     
        
 # --- GAP AND SKIP ---
        # This check only runs if a summary layer was detected earlier.
        if summary_layer:
            # Calculate the vertical gap between the bottom of the summary and the top of the banner.
            summary_bottom = summary_layer.top + summary_layer.height
            banner_top = barcode_group_layer.top
            gap = banner_top - summary_bottom

            print(f"Checking gap between summary and banner: {gap}px.")

        if gap < config.MINIMUM_GAP:
      
            skipped_file_destination = os.path.join(config.BAD_GAP_DIR, input_psd_filename)
        
      
            shutil.move(input_psd_path, skipped_file_destination)
        
            print(f"ERROR: Gap of {gap}px is less than {config.MINIMUM_GAP}px. Moved '{input_psd_filename}' to '{config.BAD_GAP_DIR}'.")
            return 

            
        
        
        
        
        
        
        
        
        
        
        
        
        
        # --- BANNER BACKGROUND CREATION ---
        target_bg_color = psd_utils.get_color_from_input_banner(psd_utils.hidden_layer)
        if target_bg_color == (255, 255, 255):
            target_bg_color = (36, 36, 36)

        original_bg_layer = psd_utils.find_background_layer(barcode_group_layer, layer_name="Rectangle 11 copy")
        if original_bg_layer:
            bg_width, bg_height = original_bg_layer.width, original_bg_layer.height
            bg_left, bg_top = original_bg_layer.left, original_bg_layer.top
            
            if original_bg_layer in barcode_group_layer:
                barcode_group_layer.remove(original_bg_layer)
                
            new_bg_image = Image.new("RGB", (bg_width, bg_height), target_bg_color)
            draw = ImageDraw.Draw(new_bg_image)
            draw.rectangle((0, 0, bg_width - 1, bg_height - 1), outline=(255, 255, 255), width=2)
            
            new_bg_layer = PixelLayer.frompil(new_bg_image)
            new_bg_layer.name = "Banner Background"
            new_bg_layer.left, new_bg_layer.top = bg_left, bg_top
            barcode_group_layer.insert(0, new_bg_layer)
        
        # --- ADD BANNER AND DYNAMIC CONTENT ---
        psd.append(barcode_group_layer)
     
        barcode_canvas = content_generator.create_custom_barcode_image(
            isbn_data, config.FONT_PATH_BOLD
        )
        final_width = vector_bbox[2] - vector_bbox[0]
        final_height = vector_bbox[3] - vector_bbox[1]
        resized_image = barcode_canvas.resize((final_width, final_height), resample=Image.LANCZOS)
        new_barcode_layer = PixelLayer.frompil(resized_image)
        new_barcode_layer.name = "Isbn_barcode"
        new_barcode_layer.left = vector_bbox[0]
        new_barcode_layer.top = vector_bbox[1]
        barcode_group_layer.append(new_barcode_layer)

        price_img = content_generator.generate_price_image(
            price_bbox, price_text, config.FONT_PATH_REGULAR, psd
        )
        new_price_layer = PixelLayer.frompil(price_img)
        new_price_layer.name = "Price"
        new_price_layer.left = price_bbox[0]
        new_price_layer.top = price_bbox[1]
        barcode_group_layer.append(new_price_layer)

        code_price_img = content_generator.generate_code_price_image(
            code_price_bbox, code_price_text, config.FONT_PATH_REGULAR, psd
        )
        new_code_price_layer = PixelLayer.frompil(code_price_img)
        new_code_price_layer.name = "Code_Price"
        new_code_price_layer.left = code_price_bbox[0]
        new_code_price_layer.top = code_price_bbox[1]
        barcode_group_layer.append(new_code_price_layer)
        
        if url_bbox:
            url_img = content_generator.gen_url(
                config.URL_TEXT, url_bbox, psd, config, override_color=summary_rgb
            )
            new_url_layer = PixelLayer.frompil(url_img)
            new_url_layer.name = "Url"
            new_url_layer.left = url_bbox[0] - 15
            new_url_layer.top = url_bbox[1]
            barcode_group_layer.append(new_url_layer)
            
            
        # --- Generate 'Double9 Books' Text Layer ---
        double9_text = "Double9 Books"
        double9_bbox = (url_bbox[0], url_bbox[1] - 50, url_bbox[2], url_bbox[3] - 50)  # adjust vertical position

     
        if double9_bbox:
            double9_img = content_generator.gen_double9_text(
                double9_text, double9_bbox, psd, config, summary_rgb
            )

            new_double9_layer = PixelLayer.frompil(double9_img)
            new_double9_layer.name = "Double9 Text"
            new_double9_layer.left = double9_bbox[0]
            new_double9_layer.top = double9_bbox[1] - 260
            barcode_group_layer.append(new_double9_layer)



        psd_utils.delete_hidden_layers(psd)

        print(f"Saving modified PSD to '{output_psd_path}'...")
        psd.save(output_psd_path)

        psd_utils.hidden_layer.clear()

        print("Processing complete.")
    
    except Exception as e:
        print(f"ERROR: Could not process file '{input_psd_filename}' due to an unexpected error. Skipping.")
        print(f"  Reason: {e}")



def main():
    """
    Reads configuration from an Excel/CSV file and processes each PSD file listed.
    """
    try:
        if config.CONFIG_FILE_PATH.endswith('.xlsx'):
            df = pd.read_excel(config.CONFIG_FILE_PATH)
        elif config.CONFIG_FILE_PATH.endswith('.csv'):
            df = pd.read_csv(config.CONFIG_FILE_PATH)
        else:
            print("Error: Configuration file must be an Excel (.xlsx) or CSV (.csv) file.")
            return
    except FileNotFoundError:
        print(f"Error: Configuration file not found at '{config.CONFIG_FILE_PATH}'")
        return
        

    for index, row in df.iterrows():
        process_psd(row)

    print("\nAll processing complete.")


if __name__ == "__main__":
    main()