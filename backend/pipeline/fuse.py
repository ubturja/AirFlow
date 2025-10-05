"""
Data fusion module: spatially and temporally align satellite and ground observations.
"""
import pandas as pd
from datetime import datetime
from typing import Dict, List, Tuple

# Handle both package import and direct execution
try:
    from .utils import (
        haversine_distance, 
        aggregate_ground_measurements, 
        align_to_hour,
        save_json
    )
except ImportError:
    from utils import (
        haversine_distance, 
        aggregate_ground_measurements, 
        align_to_hour,
        save_json
    )


def fuse_observations(tempo_data: List[Dict], 
                     ground_data: Dict,
                     radius_km: float = 10.0) -> Dict:
    """
    Fuse TEMPO satellite observations with ground station measurements.
    
    Strategy:
    1. Align all timestamps to the hour
    2. For each satellite observation:
       - Find nearby ground stations within radius_km
       - Aggregate their measurements at the same timestamp
       - Combine satellite and ground data
    
    Args:
        tempo_data: List of TEMPO observations from ingest_tempo
        ground_data: Dict with 'stations' and 'measurements' from ingest_ground
        radius_km: Radius for spatial matching (km)
    
    Returns:
        Dictionary with:
        - 'observations': List of fused records
        - 'meta': Metadata about the fusion process
    """
    if not tempo_data:
        return {'observations': [], 'meta': {'error': 'No TEMPO data provided'}}
    
    if not ground_data.get('measurements'):
        return {'observations': [], 'meta': {'error': 'No ground measurements provided'}}
    
    # Convert to DataFrames for easier processing
    tempo_df = pd.DataFrame(tempo_data)
    tempo_df['timestamp'] = pd.to_datetime(tempo_df['timestamp'])
    tempo_df['hour'] = tempo_df['timestamp'].dt.floor('H')
    
    # Process ground measurements
    measurements_df = pd.DataFrame(ground_data['measurements'])
    measurements_df['timestamp'] = pd.to_datetime(measurements_df['timestamp'])
    measurements_df['hour'] = measurements_df['timestamp'].dt.floor('H')
    
    # Filter for PM2.5 measurements
    pm25_df = measurements_df[measurements_df['parameter'] == 'PM2.5'].copy()
    
    # Create station lookup
    stations_dict = {s['station_id']: s for s in ground_data['stations']}
    
    # Fuse observations
    fused_observations = []
    fusion_stats = {
        'total_tempo_points': len(tempo_df),
        'total_ground_stations': len(ground_data['stations']),
        'matched_points': 0,
        'unmatched_points': 0,
        'avg_stations_per_point': 0
    }
    
    station_counts = []
    
    for idx, tempo_row in tempo_df.iterrows():
        sat_lat = tempo_row['lat']
        sat_lon = tempo_row['lon']
        sat_hour = tempo_row['hour']
        
        # Find ground measurements at the same hour
        hour_measurements = pm25_df[pm25_df['hour'] == sat_hour]
        
        # Find nearby stations
        nearby_measurements = []
        for _, meas_row in hour_measurements.iterrows():
            station_id = meas_row['station_id']
            if station_id not in stations_dict:
                continue
            
            station = stations_dict[station_id]
            distance = haversine_distance(sat_lat, sat_lon, 
                                         station['lat'], station['lon'])
            
            if distance <= radius_km:
                nearby_measurements.append({
                    'value': meas_row['value'],
                    'distance': distance,
                    'station_id': station_id
                })
        
        # Aggregate ground measurements
        if nearby_measurements:
            ground_values = [m['value'] for m in nearby_measurements]
            ground_stats = aggregate_ground_measurements(ground_values)
            
            fused_obs = {
                'timestamp': tempo_row['timestamp'].isoformat(),
                'lat': float(sat_lat),
                'lon': float(sat_lon),
                # Satellite measurements
                'no2': float(tempo_row['no2']),
                'o3': float(tempo_row['o3']),
                'pm25_satellite_est': float(tempo_row['pm25_est']),
                # Ground measurements (aggregated)
                'pm25_ground': ground_stats['mean'],
                'pm25_ground_std': ground_stats['std'],
                'pm25_ground_count': ground_stats['count'],
                # Quality indicators
                'quality_flag': tempo_row['quality_flag'],
                'cloud_fraction': tempo_row['cloud_fraction'],
                'fusion_radius_km': radius_km
            }
            
            fused_observations.append(fused_obs)
            fusion_stats['matched_points'] += 1
            station_counts.append(len(nearby_measurements))
        else:
            # No ground data available, keep satellite only
            fused_obs = {
                'timestamp': tempo_row['timestamp'].isoformat(),
                'lat': float(sat_lat),
                'lon': float(sat_lon),
                'no2': float(tempo_row['no2']),
                'o3': float(tempo_row['o3']),
                'pm25_satellite_est': float(tempo_row['pm25_est']),
                'pm25_ground': None,
                'pm25_ground_std': None,
                'pm25_ground_count': 0,
                'quality_flag': tempo_row['quality_flag'],
                'cloud_fraction': tempo_row['cloud_fraction'],
                'fusion_radius_km': radius_km
            }
            fused_observations.append(fused_obs)
            fusion_stats['unmatched_points'] += 1
    
    if station_counts:
        fusion_stats['avg_stations_per_point'] = sum(station_counts) / len(station_counts)
    
    # Create metadata
    meta = {
        'fusion_timestamp': datetime.utcnow().isoformat(),
        'fusion_radius_km': radius_km,
        'statistics': fusion_stats,
        'time_range': {
            'start': tempo_df['timestamp'].min().isoformat(),
            'end': tempo_df['timestamp'].max().isoformat()
        },
        'spatial_extent': {
            'lat_min': float(tempo_df['lat'].min()),
            'lat_max': float(tempo_df['lat'].max()),
            'lon_min': float(tempo_df['lon'].min()),
            'lon_max': float(tempo_df['lon'].max())
        }
    }
    
    return {
        'observations': fused_observations,
        'meta': meta
    }


def create_mock_fused_data(center: Tuple[float, float] = (37.7749, -122.4194),
                          hours: int = 24,
                          radius_km: float = 10.0,
                          output_path: str = None) -> Dict:
    """
    Create mock fused dataset using the complete pipeline.
    
    This is a convenience function for testing and demos.
    
    Args:
        center: (lat, lon) center point (default: San Francisco)
        hours: Number of hours of data to generate
        radius_km: Fusion radius in kilometers
        output_path: If provided, save JSON to this path
    
    Returns:
        Fused data dictionary
    """
    try:
        from .ingest_tempo import mock_tempo_data
        from .ingest_ground import mock_airnow_stations
    except ImportError:
        from ingest_tempo import mock_tempo_data
        from ingest_ground import mock_airnow_stations
    
    print(f"Generating mock TEMPO data for {center}...")
    tempo_data = mock_tempo_data(center, hours=hours)
    
    print(f"Generating mock ground station data...")
    ground_data = mock_airnow_stations(center, n_stations=10, hours=hours)
    
    print(f"Fusing observations (radius={radius_km}km)...")
    fused_data = fuse_observations(tempo_data, ground_data, radius_km=radius_km)
    
    print(f"Generated {len(fused_data['observations'])} fused observations")
    print(f"Matched points: {fused_data['meta']['statistics']['matched_points']}")
    
    if output_path:
        save_json(fused_data, output_path)
        print(f"Saved to {output_path}")
    
    return fused_data


if __name__ == '__main__':
    # Demo: create sample fused data
    import sys
    import os
    
    # Add parent directory to path for imports
    backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sys.path.insert(0, backend_dir)
    
    from config import config
    from pipeline.ingest_tempo import mock_tempo_data
    from pipeline.ingest_ground import mock_airnow_stations
    
    output_file = os.path.join(config.DATA_DIR, 'latest.json')
    fused = create_mock_fused_data(
        center=(37.7749, -122.4194),  # San Francisco
        hours=24,
        radius_km=config.FUSION_RADIUS_KM,
        output_path=output_file
    )
    
    print(f"\nFusion complete!")
    print(f"Total observations: {len(fused['observations'])}")
    print(f"Time range: {fused['meta']['time_range']['start']} to {fused['meta']['time_range']['end']}")
