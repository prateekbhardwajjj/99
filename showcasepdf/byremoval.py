import re, os, traceback
from psd_tools import PSDImage
from psd_tools.api.layers import Group, TypeLayer, PixelLayer
from PIL import Image, ImageDraw, ImageFont

# --- Config ---
INPUT_FOLDER = "test3"
OUTPUT_FOLDER = "test4"
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

FONT_PATH = "assets/Lato-Bold.ttf" if os.path.exists("assets/Lato-Bold.ttf") else "/usr/share/fonts/truetype/lato/Lato-Bold.ttf"

def collect_leaf_layers(layer):
    return [layer] if not isinstance(layer, Group) else [leaf for child in layer for leaf in collect_leaf_layers(child)]

def find_spine_group(psd):
    for layer in psd:
        if isinstance(layer, Group) and layer.height > 2000 and layer.width < 300:
            print(f"✓ Identified spine group: '{layer.name}'")
            return layer
    return None

def recreate_text_layer_without_by(layer, psd):
    print(f"\n Checking layer: {layer.name}")
    try:
        raw_text = str(layer.engine_dict['Editor']['Text'])
        print(f" Raw text from engine_dict: {repr(raw_text)}")
        print(f" Raw text bytes: {raw_text.encode('unicode_escape')}")
        
        text_no_quotes = raw_text.strip("'\"")
        print(f" After stripping quotes: {repr(text_no_quotes)}")
        print(f" Bytes after quote strip: {text_no_quotes.encode('unicode_escape')}")
        
        text_no_breaks = re.sub(r'([\r\n\x0d\x0a]+|\\r|\\n)+', '', text_no_quotes)
        print(f" After removing line breaks: {repr(text_no_breaks)}")
        print(f" Bytes after line break removal: {text_no_breaks.encode('unicode_escape')}")
        
        normalized_text = re.sub(r'\s+', ' ', text_no_breaks).strip()
        print(f" Fully cleaned and normalized text: {repr(normalized_text)}")
        print(f" Final bytes: {normalized_text.encode('unicode_escape')}")
        
        if normalized_text.lower().startswith('by '):
            new_text = normalized_text[3:].strip()
            print(f" Sliced 'By ' -> {repr(new_text)}")
        elif normalized_text.lower().startswith('by'):
            new_text = normalized_text[2:].strip()
            print(f" Sliced 'By' -> {repr(new_text)}")
        else:
            print(" No 'By' prefix found. No change needed.")
            return None
        
        font_size, fill_color = 40, (0, 0, 0, 255)
        try:
            style = layer.engine_dict['StyleRun']['RunArray'][0]['StyleSheet']['StyleSheetData']
            font_size = int(style.get('FontSize', 40))
            if 'FillColor' in style and 'Values' in style['FillColor'] and len(style['FillColor']['Values']) >= 3:
                fill_color = tuple(int(c * 255) for c in style['FillColor']['Values'][:3]) + (255,)
            print(f" Extracted font properties: Size={font_size}, Color={fill_color}")
        except (KeyError, IndexError, TypeError) as e:
            print(f" Could not extract font properties: {e}. Using defaults.")

        try:
            font = ImageFont.truetype(FONT_PATH, font_size)
        except IOError:
            print(f" Font '{FONT_PATH}' not found. Using default font.")
            font = ImageFont.load_default()

        bbox = font.getbbox(new_text)
        text_width, text_height = bbox[2] - bbox[0], bbox[3] - bbox[1]
        
        horizontal_img = Image.new('RGBA', (text_width, text_height), (0, 0, 0, 0))
        ImageDraw.Draw(horizontal_img).text((-bbox[0], -bbox[1]), new_text, font=font, fill=fill_color)
        
        vertical_img = horizontal_img.rotate(270, expand=True)
        aligned_img = Image.new('RGBA', (vertical_img.width, layer.height), (0, 0, 0, 0))
        aligned_img.paste(vertical_img, (0, max(0, (layer.height - vertical_img.height) // 2)), vertical_img)
        
        new_layer = PixelLayer.frompil(aligned_img, psd, f"{layer.name}_recreated")
        print(f" Original Layer Position: left={layer.left}, top={layer.top}, offset={layer.offset}")
        new_layer.offset = layer.offset
        print(f" New Layer Position set to: left={new_layer.left}, top={new_layer.top}, offset={new_layer.offset}")
        
        return new_layer
    except Exception:
        print(f" Error processing TypeLayer '{layer.name}':")
        traceback.print_exc()
        return None

def process_spine_text_layers(input_path, output_path):
    if not os.path.exists(input_path):
        print(f" Error: Input file not found at '{input_path}'")
        return

    print(f"--- Loading PSD: {input_path} ---")
    psd = PSDImage.open(input_path)
    
    spine_group = find_spine_group(psd)
    if not spine_group:
        print(" Could not find a layer group that looks like a spine. Aborting.")
        return

    layers_replaced_count = 0
    for leaf in collect_leaf_layers(spine_group)[:]:
        if isinstance(leaf, TypeLayer):
            new_pixel_layer = recreate_text_layer_without_by(leaf, psd)
            if new_pixel_layer:
                leaf_name = leaf.name
                spine_group.append(new_pixel_layer)
                leaf.delete_layer()
                print(f"✓ Replaced '{leaf_name}' with '{new_pixel_layer.name}'")
                layers_replaced_count += 1

    if layers_replaced_count == 0:
        print("\n--- No layers needed replacement. No file will be saved. ---")
        return
        
    print(f"\n--- Saving to '{output_path}' ---")
    psd.save(output_path)
    print("✓ File saved successfully!")

if __name__ == "__main__":
    for filename in os.listdir(INPUT_FOLDER):
        if not filename.lower().endswith(".psd"):
            continue
        input_path = os.path.join(INPUT_FOLDER, filename)
        output_path = os.path.join(OUTPUT_FOLDER, filename)
        process_spine_text_layers(input_path, output_path)
