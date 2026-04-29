import os
from dotenv import load_dotenv

# Explicitly load from the exact directory this config.py lives in
env_path = os.path.join(os.path.dirname(__file__), '.env')
load_dotenv(dotenv_path=env_path)

# Set your company's Google Maps API Key here to test
GOOGLE_MAPS_API_KEY = os.environ.get("GOOGLE_MAPS_API_KEY")

# Default Routing Settings
DEFAULT_REGION = "ma" # Morocco, you can switch to "sa" for Saudi Arabia if needed
