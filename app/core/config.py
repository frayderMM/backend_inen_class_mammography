import os

# Base directory for all external data (outside the project)
# You can change this path or set it via environment variable
_default_data_dir = r"C:\CAD_INEN_DATA" if os.name == "nt" else "/data"
DATA_DIR = os.getenv("CAD_INEN_DATA_DIR", _default_data_dir)

# Subdirectories
UPLOAD_DIR = os.path.join(DATA_DIR, "uploads")
ANALYSIS_DIR = os.path.join(UPLOAD_DIR, "analysis")

# Ensure directories exist
os.makedirs(ANALYSIS_DIR, exist_ok=True)
