import os
import sys
import numpy as np
import textwrap
from psd_tools import PSDImage
from psd_tools.api.layers import PixelLayer
from PIL import Image, ImageDraw, ImageFont

# --- CONFIGURATION ---
INPUT_FOLDER = "test4"
OUTPUT_FOLDER = "test5"
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

# --- FONT MAP ---
FONT_MAP = {
    "ArialMT": "/System/Library/Fonts/Supplemental/Arial.ttf",
    "Arial-Regular": "/System/Library/Fonts/Supplemental/Arial.ttf",
    "TimesNewRomanPSMT": "/System/Library/Fonts/Supplemental/Times New Roman.ttf",
    "Arial": "C:/Windows/Fonts/arial.ttf",
    "Times New Roman": "C:/Windows/Fonts/times.ttf",
}
DEFAULT_FONT_PATH = "/System/Library/Fonts/Supplemental/Arial.ttf"

class Node:
    def __init__(self, value):
        self.value = value
        self.children = []
        if hasattr(value, '__iter__') and not isinstance(value, PixelLayer):
            for layer in value:
                self.add_child(layer)
    def add_child(self, value):
        self.children.append(Node(value))

def identify_cover_parts(psd_tree):
    spine, front_page, back_page = None, None, None
    for child_node in psd_tree.children:
        child = child_node.value
        if not isinstance(child, PixelLayer) and child.height > 2000:
            if child.width < 300:
                spine = child
            elif child.width > 1000:
                if child.bbox[0] < 20 and child.bbox[1] < 20:
                    back_page = child
                else:
                    front_page = child
    return spine, front_page, back_page

def find_summary_layer(psd_object):
    biggest_layer = None
    max_area = -1
    def traverse(layers):
        nonlocal biggest_layer, max_area
        for layer in layers:
            if layer.kind == 'type' and layer.is_visible():
                area = layer.width * layer.height
                if area > max_area:
                    max_area = area
                    biggest_layer = layer
            if layer.kind == 'group' and layer.is_visible():
                traverse(layer)
    traverse(psd_object)
    return biggest_layer

def find_title_layer(psd_object, back_page):
    title_candidates = []
    back_x1, back_y1, back_x2, back_y2 = back_page.bbox
    zone_y_end = back_y1 + (back_y2 - back_y1) * 0.30

    def traverse(layers):
        for layer in layers:
            if layer.kind == 'type' and layer.is_visible():
                layer_x_center = layer.left + layer.width / 2
                layer_y_center = layer.top + layer.height / 2
                if (back_x1 < layer_x_center < back_x2) and (back_y1 < layer_y_center < zone_y_end):
                    title_candidates.append(layer)
            elif layer.kind == 'group' and layer.is_visible():
                traverse(layer)

    traverse(psd_object)
    return title_candidates

def find_banner_parent_group(psd_object):
    candidate_groups = []
    def traverse(layers):
        for layer in layers:
            if layer.kind == 'group' and (300 < layer.bbox[0] < 1400 and layer.bbox[1] > 1500):
                candidate_groups.append(layer)
            elif layer.kind == 'group':
                traverse(layer)
    traverse(psd_object)
    if not candidate_groups:
        return None
    return max(candidate_groups, key=lambda g: g.width * g.height)

def render_and_reposition_layers(back_page, summary, banner):
    print("\nRendering layers and repositioning summary...")

    TOP_MARGIN_RATIO = 0.15
    HORIZONTAL_PADDING = 0
    PARAGRAPH_GAP_MULTIPLIER = 1.5
    LINE_SPACING_EXTRA = 10
    INDENT_FIRST_LINE = False
    FIRST_LINE_INDENT = 10

    layout_area_top = back_page.top
    layout_area_bottom = banner.top
    layout_area_height = layout_area_bottom - layout_area_top

    if layout_area_height <= 0:
        print("Warning: Layout area has no height. Skipping repositioning.")
        return None, None

    print("Extracting accurate properties from engine_dict...")
    try:
        engine_data = summary.engine_dict

        run_array = engine_data.get('StyleRun', {}).get('RunArray', [])
        style_data = run_array[0].get('StyleSheet', {}).get('StyleSheetData', {}) if run_array else {}
        font_size = int(style_data.get('FontSize', 20))
        color_values = style_data.get('FillColor', {}).get('Values', [0, 0, 0, 0])
        text_color = tuple(round(c * 255) for c in color_values[1:4])
        font_path = DEFAULT_FONT_PATH
        font = ImageFont.truetype(font_path, font_size)

        raw_text_obj = engine_data.get('Editor', {}).get('Text', "")
        if isinstance(raw_text_obj, dict):
            raw_text = raw_text_obj.get('String', '')
        else:
            raw_text = str(raw_text_obj)

        raw_text = raw_text.replace('\\r\\r', '\r\r')
        raw_text = raw_text.replace('\r\r', '\n\n')
        raw_text = raw_text.encode('utf-8').decode('unicode_escape')
        raw_text = raw_text.strip("'")

        text_area_width = summary.width - 2 * HORIZONTAL_PADDING
        avg_char_width = font.getlength("abcdefghijklmnopqrstuvwxyz") / 26
        wrap_width_chars = int(text_area_width / avg_char_width) if avg_char_width > 0 else 40

        wrapped_lines = []
        for para in raw_text.split('\n\n'):
            lines = textwrap.wrap(
                para.strip(),
                width=wrap_width_chars,
                break_long_words=False,
                drop_whitespace=True
            )
            wrapped_lines.append(lines)

        line_height = font.getbbox("Ay")[3] - font.getbbox("Ay")[1]
        total_lines = sum(len(para) for para in wrapped_lines)
        total_height = total_lines * (line_height + LINE_SPACING_EXTRA) + \
                       len(wrapped_lines) * int(line_height * PARAGRAPH_GAP_MULTIPLIER)

        canvas_height = max(summary.height, total_height)
        canvas_size = (summary.width, canvas_height)
        summary_image = Image.new("RGBA", canvas_size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(summary_image)

        y_offset = 0
        for para_lines in wrapped_lines:
            for i, line in enumerate(para_lines):
                line_width = font.getlength(line)
                x = (canvas_size[0] - line_width) / 2
                if i == 0 and INDENT_FIRST_LINE:
                    x += FIRST_LINE_INDENT
                draw.text((x, y_offset), line, font=font, fill=text_color)
                y_offset += line_height + LINE_SPACING_EXTRA
            y_offset += int(line_height * PARAGRAPH_GAP_MULTIPLIER)

    except Exception as e:
        print(f"Could not use engine_dict, falling back to simple render. Error: {e}")
        summary_image = summary.composite()
        canvas_height = summary.height

    new_summary_top = layout_area_top + int(layout_area_height * TOP_MARGIN_RATIO)

    new_summary_layer = PixelLayer.frompil(summary_image)
    new_summary_layer.name = f"{summary.name} (Center Aligned)"
    new_summary_layer.left = summary.left
    new_summary_layer.top = int(new_summary_top)

    banner_image = banner.composite()
    new_banner_layer = PixelLayer.frompil(banner_image)
    new_banner_layer.name = f"{banner.name} (Pixel Copy)"
    new_banner_layer.left = banner.left
    new_banner_layer.top = banner.top

    return new_summary_layer, new_banner_layer

def replace_layer(old_layer, new_layer):
    parent = old_layer.parent
    try:
        index = parent.index(old_layer)
        parent.insert(index, new_layer)
        parent.remove(old_layer)
    except (ValueError, IndexError):
        parent.append(new_layer)
        parent.remove(old_layer)

def print_layer_details(layer, layer_type="Layer"):
    if not layer:
        print(f"--- {layer_type.upper()} ---\nCould not identify a {layer_type.lower()} layer.")
        return
    print(f"--- {layer_type.upper()} ---")
    print(f"Layer Name: {layer.name}")
    if layer.kind == 'type':
        try:
            font_name = layer.engine_dict['ResourceDict']['FontSet'][0]['Name']
            font_size = layer.engine_dict['StyleRun']['StyleSheet']['FontSize']
            print(f"Font: {font_name}, Size: {font_size:.2f}pt")
        except (AttributeError, KeyError, IndexError):
            print("Font details not found.")
    else:
        print(f"Kind: {layer.kind}")
    print(f"Bbox: {layer.bbox}")

if __name__ == "__main__":
    for file in os.listdir(INPUT_FOLDER):
        if not file.lower().endswith(".psd"):
            continue

        input_psd_path = os.path.join(INPUT_FOLDER, file)
        output_psd_path = os.path.join(OUTPUT_FOLDER, file)

        print(f"\nProcessing: {file}")
        try:
            psd = PSDImage.open(input_psd_path)

            summary = find_summary_layer(psd)
            banner_parent_group = find_banner_parent_group(psd)
            psd_tree = Node(psd)
            _, _, back_page = identify_cover_parts(psd_tree)
            title = find_title_layer(psd, back_page) if back_page else []

            if title:
                print(f"\nDeleting {len(title)} title layer(s)...")
                for t in title:
                    print_layer_details(t, "Title Layer")
                    t.parent.remove(t)
                print("Deletion successful.")
            else:
                print("No title layers found.")

            print("\n" + "="*40 + "\n      LAYER IDENTIFICATION RESULTS\n" + "="*40 + "\n")
            print_layer_details(banner_parent_group, "Old Banner Parent Group")
            print("\n" + "-"*40 + "\n")
            if title:
                for t in title:
                    print_layer_details(t, "Title Layer")
            else:
                print("No title layers found.")
            print("\n" + "-"*40 + "\n")
            print_layer_details(summary, "Summary Layer")
            print("\n" + "="*40)

            if back_page and summary and banner_parent_group:
                results = render_and_reposition_layers(back_page, summary, banner_parent_group)
                if results and all(results):
                    new_summary, new_banner = results
                    print("\nReplacing original layers with new pixel copies...")
                    replace_layer(summary, new_summary)
                    replace_layer(banner_parent_group, new_banner)
                    print("Replacement successful.")
            else:
                print("\nSkipping repositioning: could not find all necessary layers (back page, summary, banner).")

            print(f"\nSaving modified PSD to: {output_psd_path}")
            psd.save(output_psd_path)
            print("File saved successfully.")

        except Exception as e:
            print(f"\nAn error occurred while processing '{file}': {e}")
