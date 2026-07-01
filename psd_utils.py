# psd_utils.py

from psd_tools import PSDImage
from psd_tools.api.layers import Group, PixelLayer
import numpy as np

                 
# Define the list
hidden_layer = []

# Node class 
class Node:
    """A tree node to represent the layer structure of a PSD."""
    def __init__(self, value):
        self.value = value
        self.children = []

        # Recursively build the tree if the node is a PSD or a Group
        if isinstance(value, (PSDImage, Group)):
            for layer in value:
                # This logic is from your reference code
                if 300 < layer.bbox[0] < 1400 and layer.bbox[1] > 1500:
                    hidden_layer.append(layer)
                    # Note: We'll delete these layers later in main.py after processing
                self.add_child(layer)

    def add_child(self, value):
        """Adds a child node to the current node."""
        self.children.append(Node(value))

    def __repr__(self):
        return f"Node(value={self.value!r}, children={len(self.children)})"


def find_parent_group(master_psd):
    """Finds and returns the main parent group containing barcode info."""
    # --- 4.1 Find the Parent Group ---

    print("Finding the main barcode group...")
    for layer in master_psd:
        if 'group 2' in layer.name.lower():
            for l2 in layer:
                if 'group 35' in l2.name.lower():
                    for l3 in l2:
                        if 'barcode' in l3.name.lower():
                            return l3
    return None


    # --- 4.2 Find Placeholders within the Group  ---

def find_placeholders(barcode_group_layer):
    """Finds all placeholder bboxes and refs within the parent group, then deletes the original layers."""

    # Store references to layers that need to be deleted
    layers_to_delete = []

    # Find Barcode Vector
    print("Finding Barcode placeholder...")
    vector_bbox = None
    vector_layer_ref = None
    for item in barcode_group_layer:
        if 'vector' in item.name.lower():
            vector_bbox = item.bbox
            vector_layer_ref = item
            layers_to_delete.append(item)
            break
    
    # Find Price
    print("Finding Price placeholder...")
    price_bbox = None
    price_layer_ref = None
    for item in barcode_group_layer:
        if item.kind == 'type' and "$14.99" in item.text:
            price_bbox = item.bbox
            price_layer_ref = item
            layers_to_delete.append(item)
            break

    # Find Code Price
    print("Finding Code Price placeholder...")
    code_price_bbox = None
    code_price_layer_ref = None
    for item in barcode_group_layer:
        if item.kind == 'type' and "0014900" in item.text:
            code_price_bbox = item.bbox
            code_price_layer_ref = item
            layers_to_delete.append(item)
            break
        
    # Find the url
    url_bbox = None
    url_layer_ref = None
    for item in barcode_group_layer:
        if item.kind == 'type' and "www.double9books.com" in item.text:
            url_bbox = item.bbox
            url_layer_ref = item
            layers_to_delete.append(item)
            break
        
        
    # Find the "Double9 Books" text layer
    double9_text_bbox = None
    double9_layer_ref = None
    for item in barcode_group_layer:
        if item.kind == 'type' and "double9 books" in item.text.lower():
            double9_text_bbox = item.bbox
            double9_layer_ref = item
            layers_to_delete.append(item)
            break


    # Delete the layers from the group
    print(f"Deleting {len(layers_to_delete)} placeholder layers...")
    for layer in layers_to_delete:
        try:
            if layer in barcode_group_layer:
                barcode_group_layer.remove(layer)
                print(f"Deleted layer: {layer.name}")
        except Exception as e:
            print(f"Warning: Could not delete layer {layer.name}: {e}")

    return vector_bbox, price_bbox, code_price_bbox, url_bbox, double9_text_bbox
    
    
    
    # --- 5. IDENTIFY BOOK COVER COMPONENTS (FRONT, BACK, SPINE) ---    
    
    
def identify_cover_parts(psd_tree):
    """Identifies and returns spine, front_page, and back_page layers."""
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
    if spine: print(f"Identified Spine: {spine.name}")
    if front_page: print(f"Identified Front Page: {front_page.name}")
    if back_page: print(f"Identified Back Page: {back_page.name}")
    
    return spine, front_page, back_page

def find_background_layer(group, layer_name):
    """
    Finds a specific layer by name within a group.
    """
    for layer in group:
        if layer_name.lower() in layer.name.lower():
            return layer
    return None

def delete_hidden_layers(psd):
    """
    Deletes all layers that were marked as hidden during tree building.
    """
    print(f"Deleting {len(hidden_layer)} hidden layers...")
    for layer in hidden_layer:
        try:
            # Tries to find the parent container and remove the layer
            parent = getattr(layer, 'parent', None)
            if parent and hasattr(parent, 'remove') and layer in parent:
                parent.remove(layer)
                print(f"Deleted hidden layer from parent: {layer.name}")
            elif layer in psd:
                psd.remove(layer)
                print(f"Deleted hidden layer from PSD: {layer.name}")
            else:
                print(f"Warning: Could not locate parent for layer: {layer.name}")
        except Exception as e:
            print(f"Warning: Could not delete hidden layer {layer.name}: {e}")

def get_color_from_input_banner(hidden_layers_list):
    """
    Finds the background color from the widest pixel layer in the hidden layers list,
    and correctly scales the color values.
    """
    background_layer = None
    max_width = -1

    for layer in hidden_layers_list:
        if 'pixel' in layer.kind and layer.width > max_width:
            background_layer = layer
            max_width = layer.width

    if not background_layer:
        print("Warning: Could not find a suitable background layer in the hidden banner. Using white as fallback.")
        return (255, 255, 255)

    pixel_data = background_layer.numpy()

    # --- NEW: Check if the data is normalized (0.0-1.0 range) ---
    # We check the maximum value in the array. If it's 1.0 or less, it needs scaling.
    if np.max(pixel_data) <= 1.0:
        is_normalized = True
        print("Detected normalized color data (0.0-1.0). Scaling to 0-255.")
    else:
        is_normalized = False

    # This helper function extracts and correctly converts the color
    def extract_and_convert(y, x):
        pixel_color = pixel_data[y, x, :3]
        if is_normalized:
            # Scale from 0.0-1.0 to 0-255
            return tuple(int(c * 255) for c in pixel_color)
        else:
            return tuple(int(c) for c in pixel_color)

    if pixel_data.shape[0] > 10 and pixel_data.shape[1] > 10:
        return extract_and_convert(10, 10)
    else:
        print("Warning: Background layer is too small to sample pixel [10, 10]. Using center pixel instead.")
        center_y, center_x = pixel_data.shape[0] // 2, pixel_data.shape[1] // 2
        return extract_and_convert(center_y, center_x)
    
    


def find_summary_text_layer(psd_object):
    print("\n--- Searching for BIGGEST summary text layer (including nested groups) ---")

    biggest_layer = None
    max_area = -1

    def traverse(layers):
        # Use 'nonlocal' to modify the variables defined in the outer function
        nonlocal biggest_layer, max_area
        
        for layer in layers:
            # Check if the current layer is a candidate
            if layer.kind == 'type' and layer.is_visible():
                area = layer.width * layer.height
                #print(f"  - Checking layer: '{layer.name}', Area: {area}")
                if area > max_area:
                    max_area = area
                    biggest_layer = layer
            
            # If the layer is a group, recurse into it
            if layer.kind == 'group' and layer.is_visible():
                #print(f"  - Entering group: '{layer.name}'...")
                traverse(layer) # The recursive call
                #print(f"  - Leaving group: '{layer.name}'")

    # Start the traversal from the top-level layers of the PSD
    traverse(psd_object)
    
    print("--- End of search ---")

    if biggest_layer:
        print(f"Success: Identified biggest nested text layer as summary: '{biggest_layer.name}' with area {max_area}")
    else:
        print("Warning: Could not identify any visible text layer to use as the summary.")
        
    return biggest_layer



def sample_color_from_rendered_layer(layer):
    """
    Renders the given TypeLayer and returns its average RGB color as a tuple (r, g, b).
    Ignores pure white background pixels to focus on visible text color.
    """
    image = layer.composite().convert("RGB")
    np_img = np.array(image)

    # Mask out white pixels
    mask = ~np.all(np_img == [255, 255, 255], axis=2)
    pixels = np_img[mask]

    if pixels.size == 0:
        avg_color = np_img.mean(axis=(0, 1))  # fallback to full image average
    else:
        avg_color = pixels.mean(axis=0)

    return tuple(int(c) for c in avg_color)

