import streamlit as st
import os
import shutil
import subprocess
import time
import json
import glob
from pathlib import Path
from datetime import datetime

# --- CONFIG ---
INPUT_FOLDER = "test1"
FINAL_PDF_FOLDER = "testpdf"
LOG_DIR = "logs"
OUTPUT_DIRS = {
    "intermediate": "intermediate_outputs",
    "final": "testpdf",
    "backups": "backups",
    "temp": "temp_processing"
}

# Processing stages for better tracking
PROCESSING_STAGES = [
    ("1_remlogo", "Logo Removal Processing"),
    ("2_rezspine", "Spine Resizing and Adjustment"),
    ("3_byremoval", "Background Element Removal"),
    ("4_editsummary", "Summary Content Editing"),
    ("5_zpdf", "Final PDF Generation and CMYK Conversion"),
]

# Create necessary directories
for dir_path in [INPUT_FOLDER, LOG_DIR] + list(OUTPUT_DIRS.values()):
    os.makedirs(dir_path, exist_ok=True)

# --- PAGE CONFIGURATION ---
st.set_page_config(
    page_title="Book Cover Processor",
    page_icon="📘",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# --- HELPER FUNCTIONS ---
def get_latest_logs():
    """Get the latest log files from the logs directory"""
    log_files = glob.glob(os.path.join(LOG_DIR, "*.log"))
    if not log_files:
        return {}
    
    logs = {}
    for log_file in log_files:
        try:
            with open(log_file, 'r') as f:
                logs[os.path.basename(log_file)] = f.read()
        except Exception as e:
            logs[os.path.basename(log_file)] = f"Error reading log: {str(e)}"
    
    return logs

def get_processing_progress():
    """Get current processing progress if available"""
    progress_file = os.path.join(LOG_DIR, "current_progress.json")
    if os.path.exists(progress_file):
        try:
            with open(progress_file, 'r') as f:
                return json.load(f)
        except:
            return None
    return None

def get_output_files():
    """Get all output files from different directories"""
    output_files = {}
    for dir_name, dir_path in OUTPUT_DIRS.items():
        if os.path.exists(dir_path):
            files = []
            for ext in ['*.pdf', '*.png', '*.jpg', '*.jpeg', '*.psd']:
                files.extend(glob.glob(os.path.join(dir_path, ext)))
            output_files[dir_name] = files
    return output_files

# --- CUSTOM CSS FOR LANDSCAPE LAYOUT ---
st.markdown("""
<style>
    .main-header {
        text-align: center;
        padding: 1rem 0 2rem 0;
        border-bottom: 1px solid #e0e0e0;
        margin-bottom: 2rem;
    }
    
    .step-container {
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding: 1rem;
        margin: 1rem 0;
        border: 1px solid #e0e0e0;
        border-radius: 5px;
        background: #f9f9f9;
    }
    
    .step-number {
        min-width: 30px;
        height: 30px;
        border-radius: 50%;
        background: #ddd;
        color: #666;
        display: flex;
        align-items: center;
        justify-content: center;
        font-weight: bold;
        margin-right: 1rem;
    }
    
    .step-active {
        background: #0066cc;
        color: white;
    }
    
    .step-completed {
        background: #28a745;
        color: white;
    }
    
    .step-content {
        flex: 1;
    }
    
    .step-status {
        min-width: 100px;
        text-align: right;
        font-size: 0.9rem;
        color: #666;
    }
    
    .file-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
        gap: 1rem;
        margin: 1rem 0;
    }
    
    .file-card {
        border: 1px solid #e0e0e0;
        border-radius: 5px;
        padding: 1rem;
        background: #f9f9f9;
    }
    
    .file-card h4 {
        margin: 0 0 0.5rem 0;
        color: #333;
    }
    
    .file-list {
        font-size: 0.9rem;
        color: #666;
    }
    
    .log-container {
        background: #f5f5f5;
        border: 1px solid #ddd;
        border-radius: 5px;
        padding: 1rem;
        font-family: 'Courier New', monospace;
        font-size: 0.85rem;
        max-height: 300px;
        overflow-y: auto;
        white-space: pre-wrap;
    }
    
    .status-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
        gap: 1rem;
        margin: 1rem 0;
    }
    
    .status-item {
        text-align: center;
        padding: 1rem;
        border: 1px solid #e0e0e0;
        border-radius: 5px;
        background: #f9f9f9;
    }
    
    .status-number {
        font-size: 1.5rem;
        font-weight: bold;
        color: #0066cc;
    }
</style>
""", unsafe_allow_html=True)

# --- MAIN HEADER ---
st.markdown("""
<div class="main-header">
    <h1>PSD Book Cover Processor</h1>
    <p>Professional book cover processing with automated CMYK conversion</p>
</div>
""", unsafe_allow_html=True)

# --- INITIALIZE SESSION STATE ---
if 'processing_step' not in st.session_state:
    st.session_state.processing_step = 0
if 'uploaded_filename' not in st.session_state:
    st.session_state.uploaded_filename = None

# --- MAIN LAYOUT ---
# Top row: Upload and basic info
col1, col2 = st.columns([1, 1])

with col1:
    st.subheader("📁 Upload PSD File")
    uploaded_file = st.file_uploader(
        "Choose a PSD file",
        type=["psd"],
        help="Upload a Photoshop document (.psd) file for processing"
    )

with col2:
    st.subheader("📊 System Status")
    output_files = get_output_files()
    
    # Status grid
    status_cols = st.columns(4)
    with status_cols[0]:
        st.metric("Input Files", len(os.listdir(INPUT_FOLDER)) if os.path.exists(INPUT_FOLDER) else 0)
    with status_cols[1]:
        st.metric("Log Files", len(glob.glob(os.path.join(LOG_DIR, "*.log"))))
    with status_cols[2]:
        final_count = len(output_files.get('final', []))
        st.metric("Final PDFs", final_count)
    with status_cols[3]:
        total_outputs = sum(len(files) for files in output_files.values())
        st.metric("Total Outputs", total_outputs)

# --- FILE UPLOAD HANDLING ---
if uploaded_file:
    psd_filename = uploaded_file.name
    input_path = os.path.join(INPUT_FOLDER, psd_filename)
    
    # Save uploaded PSD into test1 folder
    with open(input_path, "wb") as f:
        f.write(uploaded_file.read())
    
    st.session_state.uploaded_filename = psd_filename
    st.session_state.processing_step = max(st.session_state.processing_step, 1)
    
    st.success(f"✅ File uploaded successfully: {psd_filename} ({len(uploaded_file.getvalue()) / 1024:.1f} KB)")
    
    
    
    
    
    
    
    
    
    
    
    

# --- SIMPLIFIED PROCESSING SECTION ---
st.markdown("---")
st.subheader("⚙️ Start Processing")

if st.button("🚀 Start Processing", type="primary", use_container_width=True):
    st.session_state.processing_step = 2

    progress_bar = st.progress(0)
    status_placeholder = st.empty()

    process = subprocess.Popen(
        ["python3", "main.py"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        universal_newlines=True
    )

    while process.poll() is None:
        progress_data = get_processing_progress()
        if progress_data:
            current_step = progress_data.get('current_step', 0)
            total_steps = progress_data.get('total_steps', len(PROCESSING_STAGES))
            progress_bar.progress(min(current_step / total_steps, 1.0))
            status_placeholder.text(f"Step {current_step}/{total_steps}")
        time.sleep(0.5)

    if process.returncode == 0:
        progress_bar.progress(1.0)
        status_placeholder.success("✅ Processing completed successfully!")
        st.session_state.processing_step = 3
    else:
        status_placeholder.error("❌ Processing failed. Check logs below.")



            
            
            
            
            
            
            
            
            
            

# --- RESULTS SECTION ---
if st.session_state.processing_step >= 3:
    st.markdown("---")
    st.subheader("📥 Results")
    
    # Three column layout for results
    result_col1, result_col2, result_col3 = st.columns([1, 1, 1])
    
    with result_col1:
        st.markdown("**📄 Download Files**")
        
        # Find and display download options
        base_name = os.path.splitext(st.session_state.uploaded_filename)[0]
        possible_outputs = [
            os.path.join(FINAL_PDF_FOLDER, f"{base_name}(cmyk220).pdf"),
            os.path.join(FINAL_PDF_FOLDER, f"{base_name}.pdf"),
            os.path.join(OUTPUT_DIRS["final"], f"{base_name}(cmyk220).pdf"),
            os.path.join(OUTPUT_DIRS["final"], f"{base_name}.pdf"),
        ]
        
        found_files = [f for f in possible_outputs if os.path.exists(f)]
        
        if found_files:
            for file_path in found_files:
                file_name = os.path.basename(file_path)
                file_size = os.path.getsize(file_path) / 1024
                
            with open(file_path, "rb") as f:
                st.download_button(
                    label=f"📥 {file_name}",
                    data=f,
                    file_name=file_name,
                    mime="application/pdf",
                    help=f"Download {file_name} ({file_size:.1f} KB)",
                    use_container_width=True,
                    key=f"download_{file_name}"  # 🔑 Unique key to avoid ID conflict
                )
            
        else:
            st.warning("No output files found")
    
    with result_col2:
        st.markdown("**📁 Generated Files**")
        
        output_files = get_output_files()
        for dir_name, files in output_files.items():
            if files:
                st.markdown(f"**{dir_name.title()}** ({len(files)} files)")
                for file in files[:3]:  # Show first 3 files
                    file_size = os.path.getsize(file) / 1024
                    st.text(f"• {os.path.basename(file)} ({file_size:.1f} KB)")
                if len(files) > 3:
                    st.text(f"... and {len(files) - 3} more")
    
    with result_col3:
        st.markdown("**📋 Processing Summary**")
        
        logs = get_latest_logs()
        if logs:
            st.text(f"Generated {len(logs)} log files")
            for log_name in list(logs.keys())[:3]:
                st.text(f"• {log_name}")
        
        # Show final statistics
        total_files = sum(len(files) for files in output_files.values())
        st.metric("Total Files Generated", total_files)

# --- LOGS SECTION ---
if st.session_state.processing_step >= 2:
    st.markdown("---")
    
    # Expandable logs section
    with st.expander("📋 View Processing Logs", expanded=False):
        logs = get_latest_logs()
        if logs:
            log_tabs = st.tabs(list(logs.keys()))
            for i, (log_name, log_content) in enumerate(logs.items()):
                with log_tabs[i]:
                    st.markdown(f'<div class="log-container">{log_content}</div>', unsafe_allow_html=True)
        else:
            st.info("No logs available yet")

# --- FOOTER INFO ---
st.markdown("---")
footer_col1, footer_col2 = st.columns([1, 1])

with footer_col1:
    st.markdown("""
    **About This Tool:**
    - Automated PSD to PDF conversion
    - 5-stage processing pipeline
    - CMYK color space conversion
    - Professional print specifications (220 DPI)
    """)

with footer_col2:
    st.markdown("""
    **Processing Stages:**
    1. Logo removal and cleanup
    2. Spine resizing and adjustment
    3. Background element removal
    4. Summary content editing
    5. Final PDF generation with CMYK
    """)