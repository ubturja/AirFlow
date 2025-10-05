"""
TEMPO satellite data ingestion module.
Provides mock data generator and real API stub for NASA Earthdata TEMPO.
"""
import numpy as np
import requests
from datetime import datetime, timedelta
from typing import List, Dict, Tuple, Optional

try:
    from .utils import generate_hourly_timestamps
except ImportError:
    from utils import generate_hourly_timestamps


def mock_tempo_data(center: Tuple[float, float] = (37.7749, -122.4194),
                   hours: int = 24,
                   spatial_resolution_km: float = 2.0,
                   seed: int = 42) -> List[Dict]:
    """
    Generate mock TEMPO-like satellite observations.
    
    In production, this would fetch real TEMPO data from NASA Earthdata.
    
    Args:
        center: (lat, lon) center point
        hours: Number of hours of data to generate
        spatial_resolution_km: Grid resolution in km
        seed: Random seed for reproducibility (default: 42 for deterministic demos)
    
    Returns:
        List of observations with timestamp, lat, lon, NO2, O3, etc.
    """
    # Set random seed for deterministic demo
    if seed is not None:
        np.random.seed(seed)
    
    observations = []
    
    # Generate timestamps
    from datetime import datetime
    start_time = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    timestamps = generate_hourly_timestamps(start_time, hours)
    
    # Set up spatial grid
    center_lat, center_lon = center
    
    # Create spatial grid (TEMPO-like 2x2km resolution)
    grid_size_deg = spatial_resolution_km / 111.0  # Rough conversion km to degrees
    grid_extent = 0.5  # Cover ~50km around center
    
    lat_range = np.arange(center_lat - grid_extent, center_lat + grid_extent, grid_size_deg)
    lon_range = np.arange(center_lon - grid_extent, center_lon + grid_extent, grid_size_deg)
    
    observations = []
    
    for timestamp in timestamps:
        for lat in lat_range:
            for lon in lon_range:
                # Simulate realistic pollutant concentrations with spatial and temporal variation
                
                # Distance from center affects concentration
                dist_from_center = np.sqrt((lat - center_lat)**2 + (lon - center_lon)**2)
                urban_factor = 1.5 / (1 + dist_from_center * 10)  # Higher near center
                
                # Time of day effect (higher during rush hours)
                hour_of_day = timestamp.hour
                time_factor = 1.0 + 0.3 * np.sin((hour_of_day - 6) * np.pi / 12)
                
                # NO2: Nitrogen Dioxide (10^15 molecules/cm^2)
                # Typical range: 0.5 - 5.0, urban areas can be higher
                no2_base = 2.0 + np.random.normal(0, 0.5)
                no2 = max(0.1, no2_base * urban_factor * time_factor)
                
                # O3: Ozone (DU - Dobson Units)
                # Typical tropospheric column: 20-50 DU
                o3_base = 35.0 + np.random.normal(0, 5)
                o3 = max(15.0, o3_base - urban_factor * 5)  # Lower in urban areas (titration)
                
                # PM2.5 estimate (not directly measured by TEMPO, but derived)
                # Typical range: 0-150 µg/m³
                pm25_base = 15.0 + np.random.normal(0, 5)
                pm25_est = max(0, pm25_base * urban_factor * time_factor)
                
                # Add some noise
                no2 += np.random.normal(0, 0.1)
                o3 += np.random.normal(0, 2)
                pm25_est += np.random.normal(0, 3)
                
                observations.append({
                    'timestamp': timestamp.isoformat(),
                    'lat': round(float(lat), 6),
                    'lon': round(float(lon), 6),
                    'no2': round(float(no2), 3),  # 10^15 molecules/cm^2
                    'o3': round(float(o3), 2),    # DU
                    'pm25_est': round(float(pm25_est), 2),  # µg/m³ (estimated)
                    'quality_flag': 'good',  # good, moderate, poor
                    'cloud_fraction': round(np.random.uniform(0, 0.3), 2)
                })
    
    return observations


def fetch_tempo_real(bbox: Tuple[float, float, float, float],
                    start_time: datetime,
                    end_time: datetime,
                    nasa_user: str,
                    nasa_pass: str) -> List[Dict]:
    """
    Fetch real TEMPO data from NASA Earthdata.
    
    **THIS IS A STUB** - Implement with actual NASA Earthdata API endpoints.
    
    TEMPO data access:
    1. TEMPO data is available through NASA Earthdata at:
       https://earthdata.nasa.gov/
    2. You need to authenticate using Earth data Login (URS)
    3. TEMPO products are typically accessed via:
       - Direct download from Earthdata Search
       - OPeNDAP services
       - Giovanni tool for visualization
    
    Example API endpoints (verify current URLs):
    - Earthdata Search: https://search.earthdata.nasa.gov/
    - TEMPO L2 Products: Check https://tempo.si.edu/data.html
    
    Args:
        bbox: (min_lat, min_lon, max_lat, max_lon) bounding box
        start_time: Start datetime (UTC)
        end_time: End datetime (UTC)
        nasa_user: NASA Earthdata username
        nasa_pass: NASA Earthdata password
    
    Returns:
        List of TEMPO observations in the same format as mock_tempo_data
    
    TODO: Implement real API calls
    Example implementation:
    
    ```python
    # Create authenticated session
    session = requests.Session()
    session.auth = (nasa_user, nasa_pass)
    
    # Example endpoint (verify actual URL)
    base_url = "https://earthdata.nasa.gov/api/tempo/l2"
    
    params = {
        'bbox': f"{bbox[1]},{bbox[0]},{bbox[3]},{bbox[2]}",  # lon_min,lat_min,lon_max,lat_max
        'start': start_time.isoformat(),
        'end': end_time.isoformat(),
        'product': 'NO2,O3'  # Specify which products
    }
    
    response = session.get(base_url, params=params)
    response.raise_for_status()
    
    data = response.json()
    
    # Convert to internal format
    observations = []
    for item in data['results']:
        observations.append({
            'timestamp': item['time'],
            'lat': item['latitude'],
            'lon': item['longitude'],
            'no2': item['no2_column'],
            'o3': item['o3_column'],
            'pm25_est': None,  # May need separate calculation
            'quality_flag': item['quality'],
            'cloud_fraction': item.get('cloud_fraction', 0)
        })
    
    return observations
    ```
    """
    
    raise NotImplementedError(
        "Real TEMPO API not implemented. "
        "See TODO_REAL_API.md for implementation instructions. "
        "Set DEMO_MODE=1 to use mock data."
    )


def ingest_tempo(center: Tuple[float, float],
                hours: int = 24,
                use_real_api: bool = False,
                nasa_user: Optional[str] = None,
                nasa_pass: Optional[str] = None) -> List[Dict]:
    """
    Main ingestion function that routes to mock or real API.
    
    Args:
        center: (lat, lon) tuple for region center
        hours: Number of hours to fetch
        use_real_api: If True, use real NASA API (requires credentials)
        nasa_user: NASA Earthdata username
        nasa_pass: NASA Earthdata password
    
    Returns:
        List of TEMPO observations
    """
    if use_real_api:
        if not nasa_user or not nasa_pass:
            raise ValueError("NASA credentials required for real API access")
        
        # Calculate bounding box (roughly 0.5 degrees around center)
        lat, lon = center
        bbox = (lat - 0.25, lon - 0.25, lat + 0.25, lon + 0.25)
        
        end_time = datetime.utcnow()
        start_time = end_time - timedelta(hours=hours)
        
        return fetch_tempo_real(bbox, start_time, end_time, nasa_user, nasa_pass)
    else:
        return mock_tempo_data(center, hours=hours)
