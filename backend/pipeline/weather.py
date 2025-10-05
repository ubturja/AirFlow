"""
Weather data integration module for meteorological context.
Integrates with OpenWeatherMap and NOAA APIs for temperature, wind, humidity.
"""
import os
import requests
import numpy as np
from typing import Dict, List, Optional
from datetime import datetime, timedelta


def fetch_openweather_data(lat: float, lon: float, api_key: Optional[str] = None) -> Dict:
    """
    Fetch current weather data from OpenWeatherMap API.
    
    Args:
        lat, lon: Location coordinates
        api_key: OpenWeatherMap API key (or from env)
    
    Returns:
        Dictionary with weather parameters
    """
    api_key = api_key or os.getenv('OPENWEATHER_API_KEY', '')
    
    if not api_key or api_key == 'your_api_key_here':
        # Return mock data in demo mode
        return mock_weather_data(lat, lon)
    
    try:
        url = f"https://api.openweathermap.org/data/2.5/weather"
        params = {
            'lat': lat,
            'lon': lon,
            'appid': api_key,
            'units': 'metric'
        }
        
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
        
        return {
            'temperature_c': data['main']['temp'],
            'humidity_pct': data['main']['humidity'],
            'pressure_hpa': data['main']['pressure'],
            'wind_speed_ms': data['wind']['speed'],
            'wind_direction_deg': data['wind'].get('deg', 0),
            'clouds_pct': data['clouds']['all'],
            'weather_description': data['weather'][0]['description'],
            'weather_icon': data['weather'][0]['icon'],
            'timestamp': datetime.utcnow().isoformat(),
            'source': 'OpenWeatherMap',
            'location': f"{lat:.4f}, {lon:.4f}"
        }
    except Exception as e:
        print(f"Error fetching OpenWeatherMap data: {e}")
        return mock_weather_data(lat, lon)


def mock_weather_data(lat: float, lon: float, hour: Optional[int] = None) -> Dict:
    """
    Generate realistic mock weather data for demo purposes.
    
    Args:
        lat, lon: Location coordinates
        hour: Hour of day (0-23), uses current if None
    
    Returns:
        Dictionary with weather parameters
    """
    if hour is None:
        hour = datetime.utcnow().hour
    
    # Seed with coordinates for consistency
    np.random.seed(int((lat + lon) * 10000) % 10000)
    
    # Diurnal temperature pattern (San Francisco climate)
    base_temp = 15  # Average temperature
    diurnal_variation = 5 * np.sin((hour - 6) * np.pi / 12)
    temperature = base_temp + diurnal_variation + np.random.normal(0, 1)
    
    # Humidity (inverse correlation with temperature)
    base_humidity = 75
    humidity = base_humidity - (temperature - base_temp) * 2 + np.random.normal(0, 5)
    humidity = np.clip(humidity, 30, 95)
    
    # Wind patterns (typically stronger in afternoon)
    wind_base = 3.5
    wind_variation = 2 * np.sin((hour - 14) * np.pi / 12)
    wind_speed = max(0, wind_base + wind_variation + np.random.normal(0, 1))
    
    # Wind direction (prevailing westerlies in SF)
    wind_direction = 270 + np.random.normal(0, 30)  # West ± 30°
    wind_direction = wind_direction % 360
    
    # Cloud cover
    clouds = np.random.uniform(20, 70)
    
    # Weather description based on conditions
    if clouds < 30:
        description = "clear sky"
        icon = "01d" if 6 <= hour < 18 else "01n"
    elif clouds < 60:
        description = "few clouds"
        icon = "02d" if 6 <= hour < 18 else "02n"
    else:
        description = "scattered clouds"
        icon = "03d" if 6 <= hour < 18 else "03n"
    
    return {
        'temperature_c': round(temperature, 1),
        'humidity_pct': round(humidity, 1),
        'pressure_hpa': round(1013 + np.random.normal(0, 5), 1),
        'wind_speed_ms': round(wind_speed, 1),
        'wind_direction_deg': round(wind_direction, 0),
        'clouds_pct': round(clouds, 0),
        'weather_description': description,
        'weather_icon': icon,
        'timestamp': datetime.utcnow().isoformat(),
        'source': 'Mock (Demo Mode)',
        'location': f"{lat:.4f}, {lon:.4f}"
    }


def fetch_weather_grid(locations: List[Dict], api_key: Optional[str] = None) -> List[Dict]:
    """
    Fetch weather data for multiple locations.
    
    Args:
        locations: List of {lat, lon} dictionaries
        api_key: OpenWeatherMap API key
    
    Returns:
        List of weather observations with location data
    """
    weather_grid = []
    
    for loc in locations:
        weather = fetch_openweather_data(loc['lat'], loc['lon'], api_key)
        weather.update({
            'lat': loc['lat'],
            'lon': loc['lon']
        })
        weather_grid.append(weather)
    
    return weather_grid


def calculate_wind_vector(wind_speed_ms: float, wind_direction_deg: float) -> Dict:
    """
    Convert wind speed and direction to vector components.
    
    Args:
        wind_speed_ms: Wind speed in m/s
        wind_direction_deg: Wind direction in degrees (meteorological convention)
    
    Returns:
        Dictionary with u (eastward) and v (northward) components
    """
    # Meteorological convention: direction wind is FROM
    # Convert to radians and flip to direction wind is GOING TO
    angle_rad = np.radians((wind_direction_deg + 180) % 360)
    
    u = wind_speed_ms * np.sin(angle_rad)  # Eastward component
    v = wind_speed_ms * np.cos(angle_rad)  # Northward component
    
    return {
        'u': round(u, 2),
        'v': round(v, 2),
        'magnitude': wind_speed_ms,
        'direction': wind_direction_deg
    }


def calculate_heat_index(temperature_c: float, humidity_pct: float) -> float:
    """
    Calculate heat index (feels-like temperature).
    
    Args:
        temperature_c: Temperature in Celsius
        humidity_pct: Relative humidity percentage
    
    Returns:
        Heat index in Celsius
    """
    # Convert to Fahrenheit for calculation
    T = temperature_c * 9/5 + 32
    RH = humidity_pct
    
    # Simplified heat index formula
    if T < 80:
        return temperature_c
    
    HI = (-42.379 + 2.04901523*T + 10.14333127*RH - 0.22475541*T*RH 
          - 0.00683783*T*T - 0.05481717*RH*RH + 0.00122874*T*T*RH 
          + 0.00085282*T*RH*RH - 0.00000199*T*T*RH*RH)
    
    # Convert back to Celsius
    return round((HI - 32) * 5/9, 1)


def get_weather_impact_on_aqi(weather: Dict) -> Dict:
    """
    Analyze weather impact on air quality dispersion.
    
    Args:
        weather: Weather data dictionary
    
    Returns:
        Dictionary with impact assessment
    """
    wind_speed = weather.get('wind_speed_ms', 0)
    humidity = weather.get('humidity_pct', 50)
    temperature = weather.get('temperature_c', 15)
    
    # Wind impact (higher wind = better dispersion)
    if wind_speed > 5:
        wind_impact = "Good dispersion - Strong winds clear pollutants"
        wind_score = 3
    elif wind_speed > 2:
        wind_impact = "Moderate dispersion - Light winds"
        wind_score = 2
    else:
        wind_impact = "Poor dispersion - Stagnant air traps pollutants"
        wind_score = 1
    
    # Temperature inversion risk (cold air below warm air)
    if temperature < 10:
        temp_impact = "Inversion risk - Cold air may trap pollutants"
        temp_score = 1
    elif temperature > 25:
        temp_impact = "High temperature - May increase ozone formation"
        temp_score = 2
    else:
        temp_impact = "Normal temperature conditions"
        temp_score = 3
    
    # Humidity impact
    if humidity > 80:
        humidity_impact = "High humidity - May increase particulate formation"
        humidity_score = 2
    elif humidity < 30:
        humidity_impact = "Low humidity - Dry conditions"
        humidity_score = 2
    else:
        humidity_impact = "Normal humidity levels"
        humidity_score = 3
    
    # Overall assessment
    total_score = wind_score + temp_score + humidity_score
    if total_score >= 8:
        overall = "Favorable conditions for air quality"
    elif total_score >= 6:
        overall = "Moderate meteorological conditions"
    else:
        overall = "Unfavorable conditions - pollutants may accumulate"
    
    return {
        'wind_impact': wind_impact,
        'temperature_impact': temp_impact,
        'humidity_impact': humidity_impact,
        'overall_assessment': overall,
        'dispersion_score': total_score,
        'dispersion_quality': 'Good' if total_score >= 8 else 'Moderate' if total_score >= 6 else 'Poor'
    }


if __name__ == '__main__':
    # Test weather module
    print("Weather Integration Module")
    print("=" * 60)
    
    # Test single location
    weather = mock_weather_data(37.7749, -122.4194)
    print(f"\n📍 San Francisco Weather:")
    print(f"  Temperature: {weather['temperature_c']}°C")
    print(f"  Humidity: {weather['humidity_pct']}%")
    print(f"  Wind: {weather['wind_speed_ms']} m/s from {weather['wind_direction_deg']}°")
    print(f"  Conditions: {weather['weather_description']}")
    
    # Test wind vector
    wind_vector = calculate_wind_vector(weather['wind_speed_ms'], weather['wind_direction_deg'])
    print(f"\n  Wind Vector: u={wind_vector['u']}, v={wind_vector['v']} m/s")
    
    # Test weather impact
    impact = get_weather_impact_on_aqi(weather)
    print(f"\n⚡ Weather Impact on AQI:")
    print(f"  Wind: {impact['wind_impact']}")
    print(f"  Temperature: {impact['temperature_impact']}")
    print(f"  Overall: {impact['overall_assessment']}")
    print(f"  Dispersion Score: {impact['dispersion_score']}/9 ({impact['dispersion_quality']})")
