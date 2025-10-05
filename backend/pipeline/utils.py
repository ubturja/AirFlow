"""
Utility functions for spatial operations, data processing, and serialization.
"""
import math
import json
import numpy as np
from datetime import datetime, timedelta
from typing import List, Dict, Tuple, Any


def haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    Calculate the great circle distance between two points on Earth in kilometers.
    
    Args:
        lat1, lon1: Latitude and longitude of point 1 in degrees
        lat2, lon2: Latitude and longitude of point 2 in degrees
    
    Returns:
        Distance in kilometers
    """
    R = 6371  # Earth's radius in kilometers
    
    # Convert to radians
    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    
    # Haversine formula
    a = math.sin(dlat/2)**2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(dlon/2)**2
    c = 2 * math.asin(math.sqrt(a))
    
    return R * c


def find_nearby_stations(target_lat: float, target_lon: float, 
                        stations: List[Dict], radius_km: float) -> List[Dict]:
    """
    Find all stations within a given radius of a target location.
    
    Args:
        target_lat, target_lon: Target location coordinates
        stations: List of station dictionaries with 'lat' and 'lon' keys
        radius_km: Search radius in kilometers
    
    Returns:
        List of stations within radius (with added 'distance_km' field)
    """
    nearby = []
    for station in stations:
        dist = haversine_distance(target_lat, target_lon, 
                                  station['lat'], station['lon'])
        if dist <= radius_km:
            station_copy = station.copy()
            station_copy['distance_km'] = dist
            nearby.append(station_copy)
    
    return sorted(nearby, key=lambda x: x['distance_km'])


def aggregate_ground_measurements(measurements: List[float]) -> Dict[str, float]:
    """
    Aggregate multiple ground station measurements into summary statistics.
    
    Args:
        measurements: List of measurement values
    
    Returns:
        Dictionary with mean, median, std, min, max, count
    """
    if not measurements:
        return {
            'mean': None,
            'median': None,
            'std': None,
            'min': None,
            'max': None,
            'count': 0
        }
    
    measurements = [m for m in measurements if m is not None]
    if not measurements:
        return {
            'mean': None,
            'median': None,
            'std': None,
            'min': None,
            'max': None,
            'count': 0
        }
    
    return {
        'mean': float(np.mean(measurements)),
        'median': float(np.median(measurements)),
        'std': float(np.std(measurements)),
        'min': float(np.min(measurements)),
        'max': float(np.max(measurements)),
        'count': len(measurements)
    }


def align_to_hour(timestamp: datetime) -> datetime:
    """
    Align a timestamp to the nearest hour for temporal fusion.
    
    Args:
        timestamp: Input datetime
    
    Returns:
        Datetime aligned to the hour
    """
    return timestamp.replace(minute=0, second=0, microsecond=0)


def generate_hourly_timestamps(start: datetime, hours: int) -> List[datetime]:
    """
    Generate a list of hourly timestamps.
    
    Args:
        start: Start datetime
        hours: Number of hours to generate
    
    Returns:
        List of datetime objects
    """
    return [start + timedelta(hours=i) for i in range(hours)]


def safe_float(value: Any, default: float = 0.0) -> float:
    """
    Safely convert a value to float with a default fallback.
    
    Args:
        value: Value to convert
        default: Default value if conversion fails
    
    Returns:
        Float value
    """
    try:
        return float(value) if value is not None else default
    except (ValueError, TypeError):
        return default


def calculate_aqi_from_pm25(pm25: float) -> int:
    """
    Calculate AQI from PM2.5 concentration using EPA breakpoints.
    Simplified calculation for demo purposes.
    
    Args:
        pm25: PM2.5 concentration in µg/m³
    
    Returns:
        AQI value (0-500)
    """
    if pm25 < 0:
        return 0
    
    # EPA breakpoints (simplified)
    breakpoints = [
        (0.0, 12.0, 0, 50),
        (12.1, 35.4, 51, 100),
        (35.5, 55.4, 101, 150),
        (55.5, 150.4, 151, 200),
        (150.5, 250.4, 201, 300),
        (250.5, 500.4, 301, 500),
    ]
    
    for c_low, c_high, aqi_low, aqi_high in breakpoints:
        if c_low <= pm25 <= c_high:
            # Linear interpolation
            aqi = ((aqi_high - aqi_low) / (c_high - c_low)) * (pm25 - c_low) + aqi_low
            return int(round(aqi))
    
    # If above all breakpoints
    return 500


def get_aqi_category(aqi: int) -> Dict[str, str]:
    """
    Get AQI category information.
    
    Args:
        aqi: AQI value
    
    Returns:
        Dictionary with category name, color, and description
    """
    if aqi <= 50:
        return {'category': 'Good', 'color': '#00e400', 'description': 'Air quality is satisfactory'}
    elif aqi <= 100:
        return {'category': 'Moderate', 'color': '#ffff00', 'description': 'Acceptable air quality'}
    elif aqi <= 150:
        return {'category': 'Unhealthy for Sensitive Groups', 'color': '#ff7e00', 'description': 'Sensitive groups may experience health effects'}
    elif aqi <= 200:
        return {'category': 'Unhealthy', 'color': '#ff0000', 'description': 'Everyone may begin to experience health effects'}
    elif aqi <= 300:
        return {'category': 'Very Unhealthy', 'color': '#8f3f97', 'description': 'Health alert'}
    else:
        return {'category': 'Hazardous', 'color': '#7e0023', 'description': 'Health warning of emergency conditions'}


def datetime_serializer(obj: Any) -> str:
    """
    JSON serializer for datetime objects.
    
    Args:
        obj: Object to serialize
    
    Returns:
        ISO format string for datetime objects
    """
    if isinstance(obj, datetime):
        return obj.isoformat()
    raise TypeError(f"Type {type(obj)} not serializable")


def save_json(data: Dict, filepath: str) -> None:
    """
    Save data to JSON file with datetime serialization support.
    
    Args:
        data: Dictionary to save
        filepath: Output file path
    """
    with open(filepath, 'w') as f:
        json.dump(data, f, indent=2, default=datetime_serializer)


def load_json(filepath: str) -> Dict:
    """
    Load data from JSON file.
    
    Args:
        filepath: Input file path
    
    Returns:
        Loaded dictionary
    """
    with open(filepath, 'r') as f:
        return json.load(f)
