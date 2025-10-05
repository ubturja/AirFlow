"""
Configuration loader for AirFlow backend.
Reads environment variables with safe defaults for demo mode.
"""
import os
from dotenv import load_dotenv

# Load environment variables from .env file if it exists
load_dotenv()


class Config:
    """Application configuration with environment variable support."""
    
    # NASA Earthdata credentials
    NASA_EARTHDATA_USER = os.getenv('NASA_EARTHDATA_USER', '')
    NASA_EARTHDATA_PASS = os.getenv('NASA_EARTHDATA_PASS', '')
    NASA_EARTHDATA_TOKEN = os.getenv('NASA_EARTHDATA_TOKEN', '')
    
    # AirNow API key
    AIRNOW_KEY = os.getenv('AIRNOW_KEY', '')
    
    # Pandora (optional)
    PANDORA_API_KEY = os.getenv('PANDORA_API_KEY', '')
    
    # Flask settings
    FLASK_ENV = os.getenv('FLASK_ENV', 'development')
    FLASK_DEBUG = os.getenv('FLASK_DEBUG', '1') == '1'
    
    # Demo mode: if True, use mock data generators
    DEMO_MODE = os.getenv('DEMO_MODE', '1') == '1'
    
    # Spatial fusion parameters
    FUSION_RADIUS_KM = float(os.getenv('FUSION_RADIUS_KM', '10'))
    H3_RESOLUTION = int(os.getenv('H3_RESOLUTION', '7'))
    
    # Paths (relative to backend directory)
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    DATA_DIR = os.path.join(BASE_DIR, 'data')
    MODELS_DIR = os.path.join(BASE_DIR, 'models')
    
    # Ensure directories exist
    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(MODELS_DIR, exist_ok=True)
    
    @classmethod
    def has_real_api_credentials(cls):
        """Check if real API credentials are configured."""
        has_nasa = bool(cls.NASA_EARTHDATA_USER and cls.NASA_EARTHDATA_PASS) or bool(cls.NASA_EARTHDATA_TOKEN)
        has_airnow = bool(cls.AIRNOW_KEY)
        return has_nasa and has_airnow


# Singleton config instance
config = Config()
