# content_generator.py

from io import BytesIO
from barcode import ISBN13
from barcode.writer import ImageWriter
from PIL import Image, ImageFont, ImageDraw, ImageStat, ImageOps
from psd_tools import PSDImage
import textwrap
import treepoem
import re
#from psd_utils import get_banner_background_color

def create_custom_barcode_image(isbn_data, font_path_bold):
    """Generates the complete, custom-designed barcode image."""
    print("Generating new custom ISBN barcode...")

    # Generate barcode with built-in text
    barcode_img = treepoem.generate_barcode(
        barcode_type="ean13",
        data=isbn_data,
        options={
            "includetext": True,
            "guardwhitespace": False,
            "textsize": 10,
            "textfont": "Arial-Bold"
        },
        scale=4
    ).convert("RGB")
    
    
    # Load font for top ISBN label
    try:
        font_top = ImageFont.truetype(font_path_bold, 40)
    except IOError:
        print(f"Error: Font file not found at '{font_path_bold}'. Please check the path.")
        font_top = ImageFont.load_default()

    isbn_label_top = f"ISBN {isbn_data[:3]}-{isbn_data[3:5]}-{isbn_data[5:9]}-{isbn_data[9:12]}-{isbn_data[12]}"
    char_spacing_top = 0.5

    draw_temp = ImageDraw.Draw(barcode_img)
    bbox_top = draw_temp.textbbox((0, 0), isbn_label_top, font=font_top)
    text_height_top = bbox_top[3] - bbox_top[1]

    # Final canvas 
    padding_x, padding_y = 40, 5
    canvas_width = barcode_img.width + 2 * padding_x
    canvas_height = text_height_top + barcode_img.height + 10 + 2 * padding_y
    canvas = Image.new("RGB", (canvas_width, canvas_height), (255, 255, 255))
    draw = ImageDraw.Draw(canvas)

    # Paste barcode
    barcode_y_pos = padding_y + text_height_top + 12
    canvas.paste(barcode_img, (padding_x, barcode_y_pos))

    # Draw top ISBN label
    
    horizonatal_shift = 15
    
    x_start_top = (canvas_width - sum(draw.textbbox((0, 0), c, font=font_top)[2] + char_spacing_top for c in isbn_label_top)) // 2 + horizonatal_shift
    y_pos_top = padding_y
    for char in isbn_label_top:
        draw.text((x_start_top, y_pos_top), char, font=font_top, fill=(0, 0, 0))
        x_start_top += draw.textbbox((0, 0), char, font=font_top)[2] + char_spacing_top

    return canvas







def generate_price_image(price_bbox, price_text, font_path, psd_object):
    """Generates the price layer image."""
    # --- Price Layer  ---
    try:
        price_font = ImageFont.truetype(font_path, 18)  # modify this font size
    except IOError:
        price_font = ImageFont.load_default()
        
    # --- Dynamic Color Logic ---
        
    # Determine background color by analyzing the area behind the bbox
    composite = psd_object.composite()
    x1, y1, x2, y2 = price_bbox
    region = composite.crop((x1, y1, x2, y2))

    # Compute average brightness
    grayscale = region.convert("L")
    stat = ImageStat.Stat(grayscale)
    avg_brightness = stat.mean[0]

    # Choose text color based on brightness (black for light bg, white for dark bg)
    text_color = (0, 0, 0) if avg_brightness > 127.5 else (255, 255, 255)



    price_width, price_height = price_bbox[2] - price_bbox[0], price_bbox[3] - price_bbox[1]
    new_price_img = Image.new("RGBA", (price_width, price_height), (255, 255, 255, 0))
    draw = ImageDraw.Draw(new_price_img)

    text_bbox = draw.textbbox((0, 0), price_text, font=price_font)
    text_width, text_height = text_bbox[2] - text_bbox[0], text_bbox[3] - text_bbox[1]
    x_pos, y_pos = (price_width - text_width) / 2, (price_height - text_height) / 2 - 5

    draw.text((x_pos, y_pos), price_text, fill=text_color, font=price_font)
    
    return new_price_img


   # --- Code Price Layer ---
   
def generate_code_price_image(code_price_bbox, code_price_text, font_path, psd_object):
    """Generates the code price layer image with custom tracking."""
 
    try:
        code_price_font = ImageFont.truetype(font_path, 18)  # Modify this size independently
    except IOError:
        code_price_font = ImageFont.load_default()
        
       
    # Determine background color by analyzing the area behind the bbox
    composite = psd_object.composite()
    x1, y1, x2, y2 = code_price_bbox
    region = composite.crop((x1, y1, x2, y2))
    
    # Compute average brightness
    grayscale = region.convert("L")
    stat = ImageStat.Stat(grayscale)
    avg_brightness = stat.mean[0]
    
    # Choose text color based on brightness (black for light bg, white for dark bg)
    text_color = (0, 0, 0) if avg_brightness > 127.5 else (255, 255, 255)
        
        

    code_price_width, code_price_height = code_price_bbox[2] - code_price_bbox[0], code_price_bbox[3] - code_price_bbox[1]
    new_code_price_img = Image.new("RGBA", (code_price_width, code_price_height), (255, 255, 255, 0))
    draw = ImageDraw.Draw(new_code_price_img)

    tracking = 13.5  # spacing
    total_text_width = sum(draw.textbbox((0, 0), c, font=code_price_font)[2] + tracking for c in code_price_text) - tracking
    x_pos = (code_price_width - total_text_width) / 2
    y_pos = (code_price_height - draw.textbbox((0, 0), code_price_text, font=code_price_font)[3]) / 2 - 1

    for char in code_price_text:
        draw.text((x_pos, y_pos), char, fill=text_color, font=code_price_font)
        x_pos += draw.textbbox((0, 0), char, font=code_price_font)[2] + tracking
        
    return new_code_price_img



def gen_url(url_text, url_bbox, psd_object, config, override_color=None):

    # Use the passed psd_object directly instead of re-opening the file
    composite = psd_object.composite()
    
    # Crop to bbox region
    x1, y1, x2, y2 = url_bbox
    region = composite.crop((x1, y1, x2, y2))
    
    # Use override_color if passed; otherwise fallback to brightness-based logic
    if override_color:
        r, g, b = override_color[:3]
        text_color = (r, g, b, 255)
    else:
        grayscale = region.convert("L")
        stat = ImageStat.Stat(grayscale)
        avg_brightness = stat.mean[0]
        text_color = (0, 0, 0, 255) if avg_brightness > 127.5 else (255, 255, 255, 255)


    # Create new image for the URL with a transparent background
    width = x2 - x1
    height = y2 - y1
    image = Image.new("RGBA", (width, height), (0, 0, 0, 0))

    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype(config.FONT_REGULAR_PATH, config.URL_FONT_SIZE)

    # Center the URL text
    text_bbox = draw.textbbox((0, 0), url_text, font=font)
    text_w = text_bbox[2] - text_bbox[0]
    text_h = text_bbox[3] - text_bbox[1]

    draw.text(
        ((width - text_w) / 2, (height - text_h) / 2 - 9),
        url_text,
        fill=text_color,
        font=font
    )

    return image




def create_centered_summary_image(summary_layer, font_path, font_size, psd_object):
 
    text = summary_layer.text
    original_bbox = summary_layer.bbox
    original_width = original_bbox[2] - original_bbox[0]


    print("Determining text color based on background contrast...")
   
    composite = psd_object.composite()

    region = composite.crop(original_bbox)

    grayscale_region = region.convert("L")
    stat = ImageStat.Stat(grayscale_region)

    avg_brightness = stat.mean[0]

    # If the background is bright , use black text.
    # Otherwise, use white text.
    if avg_brightness > 127.5:
        text_color = (0, 0, 0)
        print(f"Detected light background (brightness: {avg_brightness:.2f}). Using black text.")
    else:
        text_color = (255, 255, 255)
        print(f"Detected dark background (brightness: {avg_brightness:.2f}). Using white text.")


    # --- Font Loading ---
    try:
        font = ImageFont.truetype(font_path, int(font_size))
    except IOError:
        print(f"Warning: Font not found at '{font_path}'. Using default.")
        font = ImageFont.load_default()

    # --- Text Wrapping Logic (Preserving Paragraphs) ---
    avg_char_width = font.getlength("abcdefghijklmnopqrstuvwxyz") / 26
    wrap_width = int(original_width / avg_char_width) if avg_char_width > 0 else 30
    
    paragraphs = text.split('\n')
    wrapped_paragraphs = [textwrap.fill(p, width=wrap_width, subsequent_indent='  ') for p in paragraphs]
    wrapped_text = '\n'.join(wrapped_paragraphs)


    temp_draw = ImageDraw.Draw(Image.new("RGB", (0,0)))
    new_bbox = temp_draw.multiline_textbbox((0, 0), wrapped_text, font=font, align="left")
    text_width = new_bbox[2] - new_bbox[0]
    text_height = new_bbox[3] - new_bbox[1]

    padding = 10

    final_width = int(text_width + padding*2)
    final_height = int(text_height + padding*2)

    new_text_image = Image.new("RGBA", (final_width, final_height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(new_text_image)

    # Draw the final, wrapped, left-aligned text
    draw.multiline_text(
        (padding, padding),
        wrapped_text,
        fill=text_color,
        font=font,
        align="left"
    )

    return new_text_image

def gen_double9_text(text, bbox, psd_object, config, summary_rgb, text_color=None):
    """
    Generates the 'Double9 Books' image using contrast-based color selection.
    """

    composite = psd_object.composite()
    x1, y1, x2, y2 = bbox
    region = composite.crop((x1, y1, x2, y2))

    grayscale = region.convert("L")
    avg_brightness = ImageStat.Stat(grayscale).mean[0]
    text_color = (*summary_rgb, 255) if summary_rgb else (0, 0, 0, 255)

    width = x2 - x1
    height = y2 - y1
    image = Image.new("RGBA", (width, height), (0, 0, 0, 0))

    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype(config.FONT_REGULAR_PATH, config.URL_FONT_SIZE)

    text_bbox = draw.textbbox((0, 0), text, font=font)
    text_w = text_bbox[2] - text_bbox[0]
    text_h = text_bbox[3] - text_bbox[1]

    draw.text(
        ((width - text_w) / 2, (height - text_h) / 2 - 9),
        text,
        fill=text_color,
        font=font
    )

    return image
