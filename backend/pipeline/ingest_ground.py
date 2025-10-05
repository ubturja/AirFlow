"""
Ground station data ingestion module.
Supports AirNow and Pandora ground monitoring networks.
Provides mock data generator and real API stubs.
"""
import numpy as np
import requests
from datetime import datetime, timedelta
from typing import List, Dict, Tuple, Optional

try:
    from .utils import generate_hourly_timestamps
except ImportError:
    from utils import generate_hourly_timestamps


def mock_airnow_stations(center: Tuple[float, float],
                        n_stations: int = 10,
                        hours: int = 24,
                        seed: Optional[int] = 42) -> Dict:
    """
    Generate mock AirNow ground station data.
    
    AirNow provides real-time air quality data from ground monitoring stations
    across the United States.
    
    Args:
        center: (lat, lon) tuple for region center
        n_stations: Number of stations to generate
        hours: Number of hourly measurements per station
        seed: Random seed for reproducibility
    
    Returns:
        Dictionary with 'stations' list and 'measurements' list
    """
    if seed is not None:
        np.random.seed(seed)
    
    center_lat, center_lon = center
    
    # Generate station locations within ~50km radius
    stations = []
    for i in range(n_stations):
        # Random displacement in degrees (roughly 0-0.5 degrees = 0-55km)
        angle = np.random.uniform(0, 2 * np.pi)
        distance = np.random.uniform(0, 0.5)
        
        lat = center_lat + distance * np.cos(angle)
        lon = center_lon + distance * np.sin(angle)
        
        stations.append({
            'station_id': f'MOCK_{i:03d}',
            'name': f'Mock Station {i+1}',
            'lat': round(float(lat), 6),
            'lon': round(float(lon), 6),
            'agency': 'Mock EPA',
            'station_type': 'regulatory'
        })
    
    # Generate time series for each station
    start_time = datetime.utcnow().replace(minute=0, second=0, microsecond=0) - timedelta(hours=hours)
    timestamps = generate_hourly_timestamps(start_time, hours)
    
    measurements = []
    
    for station in stations:
        # Base pollution level (varies by station)
        base_pm25 = np.random.uniform(10, 30)
        
        # Distance from center affects baseline
        dist_from_center = np.sqrt((station['lat'] - center_lat)**2 + 
                                   (station['lon'] - center_lon)**2)
        urban_multiplier = 1.0 + 0.5 / (1 + dist_from_center * 5)
        
        for timestamp in timestamps:
            # Diurnal variation (higher during day)
            hour_of_day = timestamp.hour
            time_factor = 1.0 + 0.4 * np.sin((hour_of_day - 6) * np.pi / 12)
            
            # Calculate PM2.5
            pm25 = base_pm25 * urban_multiplier * time_factor
            pm25 += np.random.normal(0, 3)  # Measurement noise
            pm25 = max(0, pm25)
            
            # Optional: O3 ground measurement
            o3_base = 40 + np.random.normal(0, 10)
            o3_ppb = max(0, o3_base + 20 * np.sin((hour_of_day - 14) * np.pi / 12))
            
            measurements.append({
                'station_id': station['station_id'],
                'timestamp': timestamp.isoformat(),
                'parameter': 'PM2.5',
                'value': round(float(pm25), 2),
                'unit': 'µg/m³',
                'aqi': int(calculate_simple_aqi(pm25)),
                'valid': True
            })
            
            # Add O3 measurement
            measurements.append({
                'station_id': station['station_id'],
                'timestamp': timestamp.isoformat(),
                'parameter': 'O3',
                'value': round(float(o3_ppb), 2),
                'unit': 'ppb',
                'aqi': None,
                'valid': True
            })
    
    return {
        'stations': stations,
        'measurements': measurements
    }


def calculate_simple_aqi(pm25: float) -> int:
    """Simple AQI calculation for PM2.5."""
    if pm25 <= 12.0:
        return int(50 * pm25 / 12.0)
    elif pm25 <= 35.4:
        return int(51 + 49 * (pm25 - 12.1) / (35.4 - 12.1))
    elif pm25 <= 55.4:
        return int(101 + 49 * (pm25 - 35.5) / (55.4 - 35.5))
    elif pm25 <= 150.4:
        return int(151 + 49 * (pm25 - 55.5) / (150.4 - 55.5))
    else:
        return min(500, int(201 + 99 * (pm25 - 150.5) / (250.4 - 150.5)))


def fetch_airnow_real(bbox: Tuple[float, float, float, float],
                     start_time: datetime,
                     end_time: datetime,
                     api_key: str) -> Dict:
    """
    Fetch real AirNow data from EPA API.
    
    **THIS IS A STUB** - Implement with actual AirNow API.
    
    AirNow API documentation: https://docs.airnowapi.org/
    
    Example endpoints:
    - Current observations: https://www.airnowapi.org/aq/observation/latLong/current/
    - Historical data: https://www.airnowapi.org/aq/observation/zipCode/historical/
    
    Args:
        bbox: (min_lat, min_lon, max_lat, max_lon)
        start_time: Start datetime
        end_time: End datetime
        api_key: AirNow API key
    
    Returns:
        Dictionary with 'stations' and 'measurements' in same format as mock
    
    TODO: Implement real API calls
    Example implementation:
    
    ```python
    base_url = "https://www.airnowapi.org/aq/data/"
    
    stations = []
    measurements = []
    
    # AirNow API typically works with bounding box or specific locations
    # You may need to query multiple times for a grid of points
    
    params = {
        'startDate': start_time.strftime('%Y-%m-%dT%H'),
        'endDate': end_time.strftime('%Y-%m-%dT%H'),
        'parameters': 'PM25,OZONE',
        'bbox': f"{bbox[1]},{bbox[0]},{bbox[3]},{bbox[2]}",
        'dataType': 'B',  # Both monitors and forecast
        'format': 'application/json',
        'API_KEY': api_key
    }
    
    response = requests.get(base_url, params=params)
    response.raise_for_status()
    data = response.json()
    
    # Parse response and convert to internal format
    for item in data:
        # Extract station info
        station_id = item.get('SiteID') or item.get('ReportingArea')
        if station_id not in [s['station_id'] for s in stations]:
            stations.append({
                'station_id': station_id,
                'name': item.get('SiteName', 'Unknown'),
                'lat': item['Latitude'],
                'lon': item['Longitude'],
                'agency': item.get('Agency', 'EPA'),
                'station_type': 'regulatory'
            })
        
        # Extract measurement
        measurements.append({
            'station_id': station_id,
            'timestamp': item['UTC'],
            'parameter': item['Parameter'],
            'value': item['Value'],
            'unit': item['Unit'],
            'aqi': item.get('AQI'),
            'valid': True
        })
    
    return {'stations': stations, 'measurements': measurements}
    ```
    """
    
    raise NotImplementedError(
        "Real AirNow API not implemented. "
        "See TODO_REAL_API.md for implementation instructions. "
        "Set DEMO_MODE=1 to use mock data."
    )


def fetch_pandora_real(bbox: Tuple[float, float, float, float],
                      start_time: datetime,
                      end_time: datetime) -> Dict:
    """
    Fetch Pandora ground-based spectrometer data.
    
    Pandora provides high-quality column measurements of trace gases
    from a network of ground-based spectrometers.
    
    **THIS IS A STUB**
    
    Pandora data: https://www.pandonia-global-network.org/
    
    Args:
        bbox: Bounding box
        start_time: Start datetime
        end_time: End datetime
    
    Returns:
        Dictionary with stations and measurements
    
    TODO: Implement if Pandora data is needed for validation
    """
    raise NotImplementedError("Pandora API not implemented. Optional for demo.")


def ingest_ground(center: Tuple[float, float],
                 n_stations: int = 10,
                 hours: int = 24,
                 use_real_api: bool = False,
                 api_key: Optional[str] = None) -> Dict:
    """
    Main ingestion function for ground station data.
    
    Args:
        center: (lat, lon) tuple for region center
        n_stations: Number of stations (for mock data)
        hours: Number of hours to fetch
        use_real_api: If True, use real AirNow API
        api_key: AirNow API key
    
    Returns:
        Dictionary with 'stations' and 'measurements'
    """
    if use_real_api:
        if not api_key:
            raise ValueError("AirNow API key required for real API access")
        
        lat, lon = center
        bbox = (lat - 0.5, lon - 0.5, lat + 0.5, lon + 0.5)
        
        end_time = datetime.utcnow()
        start_time = end_time - timedelta(hours=hours)
        
        return fetch_airnow_real(bbox, start_time, end_time, api_key)
    else:
        return mock_airnow_stations(center, n_stations=n_stations, hours=hours)
