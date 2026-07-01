import os
import subprocess

# === CONFIG ===
SCRIPTS = [
    ("1_remlogo", "Remlogo.py"),
    ("2_rezspine", "Rezspine.py"),
    ("3_byremoval", "byremoval.py"),
    ("4_editsummary", "Editsummary.py"),
    ("5_zpdf", "zpdf.py"),
]

LOG_DIR = "logs"
os.makedirs(LOG_DIR, exist_ok=True)

def run_script(name, script):
    log_file = os.path.join(LOG_DIR, f"{name}.log")
    print(f"\nRunning {script}...")
    with open(log_file, "w") as log:
        result = subprocess.run(
            ["python", script],
            stdout=log,
            stderr=subprocess.STDOUT,
            text=True
        )
    if result.returncode != 0:
        print(f"Script '{script}' failed. Check log at '{log_file}'")
        exit(1)
    print(f"Finished '{script}'. Log saved to '{log_file}'")

if __name__ == "__main__":
    for name, script in SCRIPTS:
        run_script(name, script)

    print("\nAll 5 stages completed successfully!")
