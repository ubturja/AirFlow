"""
Navigation and route safety analysis module.
Provides route planning with air quality assessment.
"""
import numpy as np
from typing import List, Dict, Tuple, Optional
from datetime import datetime
import json
import os


def calculate_route_points(start_lat: float, start_lon: float,
                          end_lat: float, end_lon: float,
                          num_points: int = 20) -> List[Tuple[float, float]]:
    """
    Generate waypoints along a straight line route.
    In production, use real routing API (Google Maps, OpenRouteService, etc.)
    
    Args:
        start_lat, start_lon: Starting coordinates
        end_lat, end_lon: Destination coordinates
        num_points: Number of waypoints to generate
    
    Returns:
        List of (lat, lon) tuples along the route
    """
    lats = np.linspace(start_lat, end_lat, num_points)
    lons = np.linspace(start_lon, end_lon, num_points)
    
    return [(float(lat), float(lon)) for lat, lon in zip(lats, lons)]


def interpolate_aqi_at_point(lat: float, lon: float, 
                             observations: List[Dict]) -> Optional[float]:
    """
    Interpolate AQI at a specific point using inverse distance weighting.
    
    Args:
        lat, lon: Point coordinates
        observations: List of observations with lat, lon, pm25_ground
    
    Returns:
        Interpolated PM2.5 value or None if no nearby data
    """
    from pipeline.utils import haversine_distance, calculate_aqi_from_pm25
    
    if not observations:
        return None
    
    # Find nearby observations (within 20km)
    nearby = []
    for obs in observations:
        dist = haversine_distance(lat, lon, obs['lat'], obs['lon'])
        if dist <= 20:  # 20km radius
            pm25 = obs.get('pm25_ground') or obs.get('pm25_satellite_est', 0)
            nearby.append({'distance': dist, 'pm25': pm25})
    
    if not nearby:
        return None
    
    # Inverse distance weighting
    if len(nearby) == 1:
        return nearby[0]['pm25']
    
    weights = [1 / (d['distance'] + 0.1) for d in nearby]  # +0.1 to avoid division by zero
    weighted_pm25 = sum(w * d['pm25'] for w, d in zip(weights, nearby))
    total_weight = sum(weights)
    
    return weighted_pm25 / total_weight


def analyze_route_safety(start_lat: float, start_lon: float,
                        end_lat: float, end_lon: float,
                        observations: List[Dict],
                        travel_time_minutes: int = 30) -> Dict:
    """
    Analyze air quality safety along a route.
    
    Args:
        start_lat, start_lon: Starting point
        end_lat, end_lon: Destination
        observations: Current air quality observations
        travel_time_minutes: Estimated travel time
    
    Returns:
        Dictionary with route analysis and safety recommendations
    """
    from pipeline.utils import haversine_distance, calculate_aqi_from_pm25, get_aqi_category
    
    # Generate route waypoints
    waypoints = calculate_route_points(start_lat, start_lon, end_lat, end_lon, num_points=20)
    
    # Calculate route distance
    total_distance = haversine_distance(start_lat, start_lon, end_lat, end_lon)
    
    # Analyze AQI along route
    route_aqi_values = []
    route_pm25_values = []
    
    for lat, lon in waypoints:
        pm25 = interpolate_aqi_at_point(lat, lon, observations)
        if pm25 is not None:
            aqi = calculate_aqi_from_pm25(pm25)
            route_aqi_values.append(aqi)
            route_pm25_values.append(pm25)
    
    if not route_aqi_values:
        return {
            'error': 'No air quality data available for this route',
            'safe_to_travel': None
        }
    
    # Calculate statistics
    avg_aqi = np.mean(route_aqi_values)
    max_aqi = np.max(route_aqi_values)
    min_aqi = np.min(route_aqi_values)
    avg_pm25 = np.mean(route_pm25_values)
    
    # Determine safety level
    if max_aqi <= 50:
        safety_level = 'excellent'
        safe_to_travel = True
        mask_recommended = False
        outdoor_activity_ok = True
        recommendation = 'Air quality is excellent along your route. Safe to travel.'
    elif max_aqi <= 100:
        safety_level = 'good'
        safe_to_travel = True
        mask_recommended = False
        outdoor_activity_ok = True
        recommendation = 'Air quality is acceptable. Sensitive individuals should consider limiting prolonged outdoor exertion.'
    elif max_aqi <= 150:
        safety_level = 'moderate'
        safe_to_travel = True
        mask_recommended = True
        outdoor_activity_ok = False
        recommendation = 'Moderate air quality. Mask recommended for sensitive groups. Limit outdoor activities.'
    elif max_aqi <= 200:
        safety_level = 'unhealthy'
        safe_to_travel = False
        mask_recommended = True
        outdoor_activity_ok = False
        recommendation = 'Unhealthy air quality detected! Wear a mask. Consider postponing non-essential travel.'
    else:
        safety_level = 'hazardous'
        safe_to_travel = False
        mask_recommended = True
        outdoor_activity_ok = False
        recommendation = 'HAZARDOUS air quality! Avoid outdoor activities. Stay indoors if possible.'
    
    # Generate detailed waypoint analysis
    waypoint_details = []
    for i, (lat, lon) in enumerate(waypoints[::4]):  # Sample every 4th waypoint
        pm25 = interpolate_aqi_at_point(lat, lon, observations)
        if pm25 is not None:
            aqi = calculate_aqi_from_pm25(pm25)
            aqi_info = get_aqi_category(aqi)
            waypoint_details.append({
                'lat': lat,
                'lon': lon,
                'pm25': round(pm25, 2),
                'aqi': int(aqi),
                'category': aqi_info['category'],
                'color': aqi_info['color']
            })
    
    return {
        'start': {'lat': start_lat, 'lon': start_lon},
        'end': {'lat': end_lat, 'lon': end_lon},
        'distance_km': round(total_distance, 2),
        'estimated_time_minutes': travel_time_minutes,
        'safety_level': safety_level,
        'safe_to_travel': safe_to_travel,
        'mask_recommended': mask_recommended,
        'outdoor_activity_ok': outdoor_activity_ok,
        'recommendation': recommendation,
        'statistics': {
            'average_aqi': int(avg_aqi),
            'max_aqi': int(max_aqi),
            'min_aqi': int(min_aqi),
            'average_pm25': round(avg_pm25, 2)
        },
        'waypoints': waypoint_details,
        'analyzed_at': datetime.utcnow().isoformat()
    }


def get_safety_recommendations(aqi: int, is_sensitive_group: bool = False) -> Dict:
    """
    Get detailed safety recommendations based on AQI.
    
    Args:
        aqi: Air Quality Index value
        is_sensitive_group: Whether user is in sensitive group (children, elderly, respiratory conditions)
    
    Returns:
        Dictionary with detailed recommendations
    """
    recommendations = {
        'aqi': aqi,
        'mask_type': None,
        'outdoor_duration_limit': None,
        'activities_to_avoid': [],
        'health_precautions': [],
        'window_status': 'open',
        'air_purifier': False
    }
    
    if aqi <= 50:
        recommendations.update({
            'mask_type': 'none',
            'outdoor_duration_limit': 'unlimited',
            'activities_to_avoid': [],
            'health_precautions': ['None - air quality is good'],
            'window_status': 'open',
            'air_purifier': False
        })
    elif aqi <= 100:
        if is_sensitive_group:
            recommendations.update({
                'mask_type': 'surgical_mask',
                'outdoor_duration_limit': '4 hours',
                'activities_to_avoid': ['Prolonged vigorous outdoor activities'],
                'health_precautions': ['Monitor symptoms', 'Take breaks indoors'],
                'window_status': 'partially_open',
                'air_purifier': True
            })
        else:
            recommendations.update({
                'mask_type': 'none',
                'outdoor_duration_limit': 'unlimited',
                'activities_to_avoid': [],
                'health_precautions': ['No special precautions needed'],
                'window_status': 'open',
                'air_purifier': False
            })
    elif aqi <= 150:
        recommendations.update({
            'mask_type': 'n95' if is_sensitive_group else 'surgical_mask',
            'outdoor_duration_limit': '2 hours',
            'activities_to_avoid': ['Outdoor exercise', 'Sports', 'Heavy physical work'],
            'health_precautions': [
                'Wear mask outdoors',
                'Stay hydrated',
                'Monitor breathing',
                'Keep rescue inhaler nearby (if applicable)'
            ],
            'window_status': 'closed',
            'air_purifier': True
        })
    elif aqi <= 200:
        recommendations.update({
            'mask_type': 'n95',
            'outdoor_duration_limit': '1 hour',
            'activities_to_avoid': [
                'All outdoor exercise',
                'Prolonged outdoor exposure',
                'Outdoor sports',
                'Walking/jogging'
            ],
            'health_precautions': [
                'Always wear N95 mask outdoors',
                'Minimize outdoor time',
                'Stay in air-conditioned spaces',
                'Consult doctor if symptoms worsen'
            ],
            'window_status': 'closed',
            'air_purifier': True
        })
    else:  # > 200
        recommendations.update({
            'mask_type': 'n95_or_respirator',
            'outdoor_duration_limit': '15 minutes maximum',
            'activities_to_avoid': [
                'ALL outdoor activities',
                'Opening windows',
                'Non-essential travel'
            ],
            'health_precautions': [
                'STAY INDOORS',
                'Seal windows and doors',
                'Use air purifier on high',
                'Seek medical attention if experiencing symptoms',
                'Consider evacuation if conditions persist'
            ],
            'window_status': 'sealed',
            'air_purifier': True
        })
    
    return recommendations
