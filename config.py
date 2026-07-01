# config.py

import os

# Directory where your input PSD files are stored.
INPUT_PSD_DIR = "input_psds"

# Directory where the modified PSD files will be saved.
OUTPUT_PSD_DIR = "output_psds"

# Path to your Excel or CSV configuration file.
CONFIG_FILE_PATH = "testingspine.xlsx" # Or "book_data.csv"

# Path to the master PSD file.
MASTER_PSD_PATH = "12947almostfinal.psd"

# --- Data for generation ---
# The URL is now static and will be the same for all books.
URL_TEXT = "www.double9books.com"
URL_FONT_SIZE = 35

# Font paths (These remain constant)
FONT_PATH_BOLD = "C:/Windows/Fonts/arialbd.ttf"
FONT_PATH_REGULAR = os.path.join(os.path.dirname(__file__), "fonts", "Lato-Bold.ttf")
FONT_REGULAR_PATH = os.path.join(os.path.dirname(__file__), "fonts", "Lato-Regular.ttf")

MINIMUM_GAP = 25

SUMMARY_FONT_SIZE = 15

CMYK_DIR = "skipped_cmyk_files"

# ADD this new directory for bad gap files
BAD_GAP_DIR = "skipped_gap_files"

# --- Create output directory if it doesn't exist ---
if not os.path.exists(OUTPUT_PSD_DIR):
    os.makedirs(OUTPUT_PSD_DIR)
    
if not os.path.exists(CMYK_DIR):
    os.makedirs(CMYK_DIR)

# ADD a check to create the new directory
if not os.path.exists(BAD_GAP_DIR):
    os.makedirs(BAD_GAP_DIR)
    
    
    
# config.py

'''# --- 1. INITIAL SETUP & CONSTANTS ---

# File and folder paths
INPUT_PSD_PATH = "12082.psd"
MASTER_PSD_PATH = "12947-masterlogo.psd"
OUTPUT_PSD_PATH = "11716_modified.psd"
FINAL_CROPPED_PSD_PATH = "11716_new_modified.psd"

# Data for generation
ISBN_DATA = '9780321765723'
PRICE_TEXT = "$12.99"
CODE_PRICE_TEXT = "0012990"
URL_FONT_SIZE = 35 
URL_TEXT = "www.double9books.com"


# Font paths
FONT_PATH_BOLD = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
FONT_PATH_REGULAR = "/System/Library/Fonts/Supplemental/Lato-Bold.ttf" # price/code price - Lato Bold 5
FONT_REGULAR_PATH = "/System/Library/Fonts/Supplemental/Lato-Regular.ttf"  #url - Lora Regular 8'''