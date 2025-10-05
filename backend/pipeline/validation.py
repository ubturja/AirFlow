"""
Scientific validation module for model performance assessment.
Compares forecasts against ground truth data with spatial and temporal analysis.
"""
import numpy as np
import pandas as pd
from typing import Dict, List, Tuple, Optional
from datetime import datetime, timedelta
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score
import json


def calculate_spatial_correlation(predictions: List[Dict], 
                                  ground_truth: List[Dict],
                                  distance_threshold: float = 0.01) -> Dict:
    """
    Calculate spatial correlation between predictions and ground truth stations.
    
    Args:
        predictions: List of {lat, lon, pm25_pred, timestamp}
        ground_truth: List of {lat, lon, pm25_actual, station_id, timestamp}
        distance_threshold: Max distance in degrees to match predictions (~1km)
    
    Returns:
        Dictionary with correlation metrics and matched pairs
    """
    matched_pairs = []
    
    # Match predictions to nearest ground truth stations
    for pred in predictions:
        pred_lat, pred_lon = pred['lat'], pred['lon']
        pred_pm25 = pred.get('pm25_pred', pred.get('pm25'))
        pred_time = pred.get('timestamp')
        
        # Find nearest ground truth station
        min_dist = float('inf')
        nearest_truth = None
        
        for truth in ground_truth:
            truth_lat, truth_lon = truth['lat'], truth['lon']
            truth_time = truth.get('timestamp')
            
            # Calculate distance (Euclidean approximation)
            dist = np.sqrt((pred_lat - truth_lat)**2 + (pred_lon - truth_lon)**2)
            
            # Check time alignment (within 1 hour)
            time_match = True
            if pred_time and truth_time:
                time_diff = abs((pred_time - truth_time).total_seconds() / 3600)
                time_match = time_diff < 1.0
            
            if dist < min_dist and dist < distance_threshold and time_match:
                min_dist = dist
                nearest_truth = truth
        
        if nearest_truth:
            matched_pairs.append({
                'pred_lat': pred_lat,
                'pred_lon': pred_lon,
                'pred_pm25': pred_pm25,
                'actual_pm25': nearest_truth.get('pm25_actual', nearest_truth.get('pm25')),
                'station_id': nearest_truth.get('station_id', 'unknown'),
                'distance_km': min_dist * 111,  # Convert degrees to km
                'timestamp': pred_time
            })
    
    if len(matched_pairs) == 0:
        return {
            'n_matched': 0,
            'rmse': None,
            'mae': None,
            'r2': None,
            'correlation': None,
            'matched_pairs': []
        }
    
    # Calculate metrics
    y_pred = np.array([p['pred_pm25'] for p in matched_pairs])
    y_true = np.array([p['actual_pm25'] for p in matched_pairs])
    
    rmse = float(np.sqrt(mean_squared_error(y_true, y_pred)))
    mae = float(mean_absolute_error(y_true, y_pred))
    r2 = float(r2_score(y_true, y_pred))
    correlation = float(np.corrcoef(y_true, y_pred)[0, 1])
    
    # Calculate per-station statistics
    station_stats = {}
    for pair in matched_pairs:
        station_id = pair['station_id']
        if station_id not in station_stats:
            station_stats[station_id] = {
                'errors': [],
                'lat': pair['pred_lat'],
                'lon': pair['pred_lon']
            }
        error = abs(pair['pred_pm25'] - pair['actual_pm25'])
        station_stats[station_id]['errors'].append(error)
    
    # Compute mean error per station
    for station_id, stats in station_stats.items():
        stats['mean_error'] = np.mean(stats['errors'])
        stats['n_samples'] = len(stats['errors'])
    
    return {
        'n_matched': len(matched_pairs),
        'rmse': round(rmse, 2),
        'mae': round(mae, 2),
        'r2': round(r2, 3),
        'correlation': round(correlation, 3),
        'matched_pairs': matched_pairs[:10],  # First 10 for display
        'station_stats': station_stats,
        'validation_summary': {
            'excellent': int(np.sum(np.abs(y_pred - y_true) < 5)),      # <5 µg/m³ error
            'good': int(np.sum((np.abs(y_pred - y_true) >= 5) & (np.abs(y_pred - y_true) < 10))),
            'moderate': int(np.sum((np.abs(y_pred - y_true) >= 10) & (np.abs(y_pred - y_true) < 15))),
            'poor': int(np.sum(np.abs(y_pred - y_true) >= 15))
        }
    }


def calculate_temporal_validation(time_series_pred: pd.DataFrame,
                                  time_series_actual: pd.DataFrame) -> Dict:
    """
    Calculate temporal validation metrics for time series forecasts.
    
    Args:
        time_series_pred: DataFrame with columns [timestamp, pm25_pred]
        time_series_actual: DataFrame with columns [timestamp, pm25_actual]
    
    Returns:
        Dictionary with temporal metrics and trend analysis
    """
    # Merge on timestamp
    merged = pd.merge(time_series_pred, time_series_actual, on='timestamp', how='inner')
    
    if len(merged) == 0:
        return {
            'n_points': 0,
            'rmse': None,
            'mae': None,
            'r2': None,
            'trend_match': None
        }
    
    y_pred = merged['pm25_pred'].values
    y_actual = merged['pm25_actual'].values
    
    # Core metrics
    rmse = float(np.sqrt(mean_squared_error(y_actual, y_pred)))
    mae = float(mean_absolute_error(y_actual, y_pred))
    r2 = float(r2_score(y_actual, y_pred))
    
    # Trend analysis (are we predicting the right direction of change?)
    pred_diff = np.diff(y_pred)
    actual_diff = np.diff(y_actual)
    trend_match = float(np.mean(np.sign(pred_diff) == np.sign(actual_diff)))
    
    # Peak detection accuracy
    pred_peaks = (y_pred > np.roll(y_pred, 1)) & (y_pred > np.roll(y_pred, -1))
    actual_peaks = (y_actual > np.roll(y_actual, 1)) & (y_actual > np.roll(y_actual, -1))
    peak_match = float(np.sum(pred_peaks & actual_peaks) / max(np.sum(actual_peaks), 1))
    
    return {
        'n_points': len(merged),
        'rmse': round(rmse, 2),
        'mae': round(mae, 2),
        'r2': round(r2, 3),
        'trend_match': round(trend_match, 3),  # Fraction of correct trend directions
        'peak_match': round(peak_match, 3),    # Fraction of correctly predicted peaks
        'time_series': [
            {
                'timestamp': str(row['timestamp']),
                'predicted': round(row['pm25_pred'], 2),
                'actual': round(row['pm25_actual'], 2),
                'error': round(abs(row['pm25_pred'] - row['pm25_actual']), 2)
            }
            for _, row in merged.head(24).iterrows()  # First 24 hours
        ]
    }


def generate_validation_report(predictions: List[Dict],
                               ground_truth: List[Dict],
                               model_name: str = "AirFlow") -> Dict:
    """
    Generate comprehensive validation report with spatial and temporal analysis.
    
    Args:
        predictions: Model predictions
        ground_truth: Ground truth observations
        model_name: Name of the model
    
    Returns:
        Complete validation report
    """
    # Spatial validation
    spatial = calculate_spatial_correlation(predictions, ground_truth)
    
    # Temporal validation (if time series data available)
    temporal = None
    if len(predictions) > 10 and len(ground_truth) > 10:
        # Convert to time series format
        pred_df = pd.DataFrame(predictions)
        truth_df = pd.DataFrame(ground_truth)
        
        if 'timestamp' in pred_df.columns and 'timestamp' in truth_df.columns:
            pred_df = pred_df[['timestamp', 'pm25']].rename(columns={'pm25': 'pm25_pred'})
            truth_df = truth_df[['timestamp', 'pm25']].rename(columns={'pm25': 'pm25_actual'})
            temporal = calculate_temporal_validation(pred_df, truth_df)
    
    # Overall assessment
    overall_score = 0
    if spatial['r2'] is not None:
        overall_score = spatial['r2'] * 100
    
    grade = 'F'
    if overall_score >= 90:
        grade = 'A'
    elif overall_score >= 80:
        grade = 'B'
    elif overall_score >= 70:
        grade = 'C'
    elif overall_score >= 60:
        grade = 'D'
    
    report = {
        'model_name': model_name,
        'validation_timestamp': datetime.utcnow().isoformat(),
        'spatial_validation': spatial,
        'temporal_validation': temporal,
        'overall_assessment': {
            'score': round(overall_score, 1),
            'grade': grade,
            'confidence': 'High' if spatial['n_matched'] > 20 else 'Medium' if spatial['n_matched'] > 10 else 'Low',
            'recommendation': _get_recommendation(spatial, temporal)
        }
    }
    
    return report


def _get_recommendation(spatial: Dict, temporal: Optional[Dict]) -> str:
    """Generate recommendation based on validation metrics."""
    if spatial['r2'] is None or spatial['r2'] < 0.5:
        return "Model needs improvement. Consider adding more features or training data."
    elif spatial['r2'] < 0.7:
        return "Model shows good performance. Further calibration may improve accuracy."
    elif spatial['r2'] < 0.85:
        return "Model demonstrates strong performance suitable for operational forecasting."
    else:
        return "Model achieves excellent accuracy comparable to research-grade systems."


def create_validation_visualization_data(spatial_validation: Dict) -> Dict:
    """
    Create data structure for frontend validation visualization.
    
    Args:
        spatial_validation: Output from calculate_spatial_correlation
    
    Returns:
        Data formatted for map overlay
    """
    if not spatial_validation.get('station_stats'):
        return {'stations': [], 'summary': None}
    
    stations = []
    for station_id, stats in spatial_validation['station_stats'].items():
        # Color code by accuracy
        mean_error = stats['mean_error']
        if mean_error < 5:
            color = '#28a745'  # Green (excellent)
            accuracy = 'Excellent'
        elif mean_error < 10:
            color = '#ffc107'  # Yellow (good)
            accuracy = 'Good'
        elif mean_error < 15:
            color = '#fd7e14'  # Orange (moderate)
            accuracy = 'Moderate'
        else:
            color = '#dc3545'  # Red (poor)
            accuracy = 'Poor'
        
        stations.append({
            'station_id': station_id,
            'lat': stats['lat'],
            'lon': stats['lon'],
            'mean_error': round(mean_error, 2),
            'n_samples': stats['n_samples'],
            'color': color,
            'accuracy': accuracy
        })
    
    return {
        'stations': stations,
        'summary': {
            'total_stations': len(stations),
            'avg_error': round(np.mean([s['mean_error'] for s in stations]), 2),
            'validation_score': spatial_validation.get('r2', 0)
        }
    }


def mock_ground_truth_data(n_stations: int = 5, n_hours: int = 24) -> List[Dict]:
    """
    Generate mock ground truth data for validation testing.
    San Francisco region with realistic AQI patterns.
    
    Args:
        n_stations: Number of ground stations
        n_hours: Number of hours of data
    
    Returns:
        List of ground truth observations
    """
    np.random.seed(42)
    
    # San Francisco region stations
    stations = [
        {'id': 'SF-Downtown', 'lat': 37.7749, 'lon': -122.4194},
        {'id': 'SF-Mission', 'lat': 37.7599, 'lon': -122.4148},
        {'id': 'Oakland', 'lat': 37.8044, 'lon': -122.2712},
        {'id': 'Berkeley', 'lat': 37.8715, 'lon': -122.2730},
        {'id': 'San-Jose', 'lat': 37.3382, 'lon': -121.8863}
    ][:n_stations]
    
    observations = []
    base_time = datetime(2025, 10, 1, 0, 0)
    
    for station in stations:
        # Each station has unique baseline PM2.5
        baseline = np.random.uniform(8, 15)
        
        for hour in range(n_hours):
            timestamp = base_time + timedelta(hours=hour)
            
            # Diurnal pattern (higher during day)
            diurnal = 5 * np.sin((hour - 6) * np.pi / 12)
            
            # Rush hour spikes
            rush_hour = 0
            if hour in [7, 8, 17, 18]:
                rush_hour = np.random.uniform(3, 8)
            
            # Random variation
            noise = np.random.normal(0, 2)
            
            pm25 = max(0, baseline + diurnal + rush_hour + noise)
            
            observations.append({
                'station_id': station['id'],
                'lat': station['lat'],
                'lon': station['lon'],
                'pm25': round(pm25, 2),
                'pm25_actual': round(pm25, 2),
                'timestamp': timestamp
            })
    
    return observations


if __name__ == '__main__':
    # Test validation module
    print("Scientific Validation Module")
    print("=" * 60)
    
    # Generate mock data
    ground_truth = mock_ground_truth_data(n_stations=5, n_hours=24)
    
    # Simulate predictions (with some error)
    predictions = []
    for obs in ground_truth:
        pred_error = np.random.normal(0, 3)  # ±3 µg/m³ typical error
        predictions.append({
            'lat': obs['lat'],
            'lon': obs['lon'],
            'pm25': obs['pm25'] + pred_error,
            'pm25_pred': obs['pm25'] + pred_error,
            'timestamp': obs['timestamp']
        })
    
    # Run validation
    report = generate_validation_report(predictions, ground_truth)
    
    print(f"\nValidation Results:")
    print(f"  Spatial R²: {report['spatial_validation']['r2']}")
    print(f"  RMSE: {report['spatial_validation']['rmse']} µg/m³")
    print(f"  MAE: {report['spatial_validation']['mae']} µg/m³")
    print(f"  Matched Stations: {report['spatial_validation']['n_matched']}")
    print(f"\nOverall Score: {report['overall_assessment']['score']}/100 (Grade: {report['overall_assessment']['grade']})")
    print(f"Recommendation: {report['overall_assessment']['recommendation']}")
