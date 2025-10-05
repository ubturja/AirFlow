"""
AirFlow Flask API Server with Real-time Updates
Provides REST endpoints for air quality data ingestion, fusion, modeling, prediction, and navigation.
"""
import os
import sys
import json
import numpy as np
from datetime import datetime, timedelta
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
from flask_socketio import SocketIO, emit

# Add backend to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import config
from pipeline.ingest_tempo import mock_tempo_data
from pipeline.ingest_ground import ingest_ground
from pipeline.fuse import fuse_observations
from pipeline.train_model import train_baseline, predict, load_model
from pipeline.utils import save_json, load_json, calculate_aqi_from_pm25, get_aqi_category
from pipeline.explainability import (
    generate_explainability_report,
    get_tree_feature_importance,
    calculate_prediction_uncertainty,
    get_confidence_level
)
from navigation import analyze_route_safety, get_safety_recommendations
from route_optimizer import compare_routes, find_cleanest_route
from realtime_updater import RealtimeDataUpdater

app = Flask(__name__, static_folder='../frontend', static_url_path='')
app.config['SECRET_KEY'] = 'airflow-secret-key-change-in-production'
CORS(app)  # Enable CORS for frontend access

# Initialize SocketIO for real-time updates (using threading mode for better compatibility)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading', logger=False, engineio_logger=False)

# Global model cache
_model_cache = None

# Initialize real-time updater
realtime_updater = RealtimeDataUpdater(
    update_interval_seconds=300,  # Update every 5 minutes
    socketio=socketio
)


@app.route('/health', methods=['GET'])
def health():
    """
    Health check endpoint.
    Returns: {"status": "ok"}
    """
    return jsonify({'status': 'ok'}), 200


@app.route('/ingest', methods=['POST'])
def ingest():
    """
    Run the complete data ingestion and fusion pipeline.
    
    Optional POST body (JSON):
    {
        "center": [lat, lon],
        "hours": 24,
        "n_stations": 10,
        "radius_km": 10.0
    }
    
    Returns: {"ok": true, "records": N, "output_file": "..."}
    """
    try:
        # Parse request parameters
        params = request.get_json() or {}
        center = tuple(params.get('center', [37.7749, -122.4194]))  # Default: San Francisco
        hours = params.get('hours', 24)
        n_stations = params.get('n_stations', 10)
        radius_km = params.get('radius_km', config.FUSION_RADIUS_KM)
        
        print(f"Starting ingestion for center={center}, hours={hours}")
        
        # Determine if we should use real APIs
        use_real = not config.DEMO_MODE and config.has_real_api_credentials()
        
        # Step 1: Ingest TEMPO data
        print("Ingesting TEMPO data...")
        tempo_data = mock_tempo_data(
            center=center,
            hours=hours
        )
        print(f"Retrieved {len(tempo_data)} TEMPO observations")
        
        # Step 2: Ingest ground station data
        print("Ingesting ground station data...")
        ground_data = ingest_ground(
            center=center,
            n_stations=n_stations,
            hours=hours,
            use_real_api=use_real,
            api_key=config.AIRNOW_KEY if use_real else None
        )
        print(f"Retrieved {len(ground_data['stations'])} stations, "
              f"{len(ground_data['measurements'])} measurements")
        
        # Step 3: Fuse observations
        print("Fusing observations...")
        fused_data = fuse_observations(tempo_data, ground_data, radius_km=radius_km)
        
        # Save to latest.json
        output_path = os.path.join(config.DATA_DIR, 'latest.json')
        save_json(fused_data, output_path)
        
        print(f"Fusion complete: {len(fused_data['observations'])} observations")
        print(f"Saved to {output_path}")
        
        return jsonify({
            'ok': True,
            'records': len(fused_data['observations']),
            'output_file': output_path,
            'meta': fused_data['meta']
        }), 200
        
    except Exception as e:
        print(f"Error in ingestion: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({
            'ok': False,
            'error': str(e)
        }), 500


@app.route('/train', methods=['POST'])
def train():
    """
    Train prediction model on latest fused data.
    
    Optional POST body (JSON):
    {
        "model_type": "auto",  # auto, rf, linear, dummy
        "input_file": "latest.json"
    }
    
    Returns: {"ok": true, "model_path": "...", "metrics": {...}}
    """
    global _model_cache
    
    try:
        params = request.get_json() or {}
        model_type = params.get('model_type', 'auto')
        input_file = params.get('input_file', 'latest.json')
        
        # Input and output paths
        fused_data_path = os.path.join(config.DATA_DIR, input_file)
        model_path = os.path.join(config.MODELS_DIR, 'model.joblib')
        
        if not os.path.exists(fused_data_path):
            return jsonify({
                'ok': False,
                'error': f'Fused data file not found: {fused_data_path}. Run /ingest first.'
            }), 400
        
        print(f"Training {model_type} model on {fused_data_path}...")
        
        # Train model
        results = train_baseline(
            fused_data_path=fused_data_path,
            model_output_path=model_path,
            model_type=model_type
        )
        
        # Clear model cache to force reload
        _model_cache = None
        
        print("Training complete!")
        
        return jsonify({
            'ok': True,
            'model_path': model_path,
            'model_type': results['model_type'],
            'training_samples': results['training_samples'],
            'metrics': results.get('metrics', {}),
            'feature_importance': results.get('feature_importance', {})
        }), 200
        
    except Exception as e:
        print(f"Error in training: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({
            'ok': False,
            'error': str(e)
        }), 500


@app.route('/data/latest', methods=['GET'])
def get_latest_data():
    """
    Get the latest fused data.
    
    Returns: JSON with observations and metadata
    """
    try:
        data_path = os.path.join(config.DATA_DIR, 'latest.json')
        
        if not os.path.exists(data_path):
            return jsonify({
                'error': 'No data available. Run /ingest first.'
            }), 404
        
        data = load_json(data_path)
        return jsonify(data), 200
        
    except Exception as e:
        return jsonify({
            'error': str(e)
        }), 500


@app.route('/predict', methods=['GET'])
def predict_location():
    """
    Predict 6-hour air quality forecast for a location.
    
    Query parameters:
    - lat: Latitude
    - lon: Longitude
    
    Returns: {"lat": ..., "lon": ..., "forecast": [{hour: 1, pm25: ..., aqi: ...}, ...]}
    """
    global _model_cache
    
    try:
        # Get query parameters
        lat = request.args.get('lat', type=float)
        lon = request.args.get('lon', type=float)
        
        if lat is None or lon is None:
            return jsonify({
                'error': 'Missing required parameters: lat, lon'
            }), 400
        
        # Load model (with caching)
        model_path = os.path.join(config.MODELS_DIR, 'model.joblib')
        
        if not os.path.exists(model_path):
            return jsonify({
                'error': 'No trained model available. Run /train first.'
            }), 404
        
        if _model_cache is None:
            print("Loading model...")
            _model_cache = load_model(model_path)
        
        model_info = _model_cache
        
        # Load latest data to get recent conditions
        data_path = os.path.join(config.DATA_DIR, 'latest.json')
        if os.path.exists(data_path):
            fused_data = load_json(data_path)
            observations = fused_data['observations']
        else:
            observations = []
        
        # Find nearest observation for baseline features
        if observations:
            # Calculate distances and find nearest
            from pipeline.utils import haversine_distance
            
            nearest_obs = min(observations, 
                            key=lambda o: haversine_distance(lat, lon, o['lat'], o['lon']))
            
            base_features = {
                'no2': nearest_obs.get('no2', 2.0),
                'o3': nearest_obs.get('o3', 35.0),
                'pm25_satellite_est': nearest_obs.get('pm25_satellite_est', 20.0),
                'cloud_fraction': nearest_obs.get('cloud_fraction', 0.1)
            }
        else:
            # Use default features if no data available
            base_features = {
                'no2': 2.0,
                'o3': 35.0,
                'pm25_satellite_est': 20.0,
                'cloud_fraction': 0.1
            }
        
        # Generate 6-hour forecast
        forecast = []
        current_time = datetime.utcnow()
        
        for hour_ahead in range(1, 7):
            future_time = current_time + timedelta(hours=hour_ahead)
            hour_of_day = future_time.hour
            
            # Prepare features
            features = {
                **base_features,
                'lat': lat,
                'lon': lon,
                'hour_sin': float(np.sin(2 * np.pi * hour_of_day / 24)),
                'hour_cos': float(np.cos(2 * np.pi * hour_of_day / 24))
            }
            
            # Apply simple persistence with slight decay for uncertainty
            # (In production, use more sophisticated forecasting)
            features['pm25_satellite_est'] *= (1.0 + np.random.normal(0, 0.05))
            
            # Predict
            pm25_pred = predict(model_info, features)
            
            # Calculate AQI
            aqi = calculate_aqi_from_pm25(pm25_pred)
            aqi_info = get_aqi_category(aqi)
            
            forecast.append({
                'hour': hour_ahead,
                'timestamp': future_time.isoformat(),
                'pm25': round(pm25_pred, 2),
                'aqi': aqi,
                'category': aqi_info['category'],
                'color': aqi_info['color']
            })
        
        return jsonify({
            'lat': lat,
            'lon': lon,
            'forecast': forecast,
            'model_type': model_info['model_type'],
            'predicted_at': current_time.isoformat()
        }), 200
        
    except Exception as e:
        print(f"Error in prediction: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({
            'error': str(e)
        }), 500


@app.route('/navigate', methods=['POST'])
def navigate():
    """
    Analyze route safety and provide recommendations.
    
    POST body:
    {
        "start_lat": 37.7749,
        "start_lon": -122.4194,
        "end_lat": 37.8049,
        "end_lon": -122.4294,
        "travel_time_minutes": 30,
        "is_sensitive_group": false
    }
    
    Returns: Route analysis with safety recommendations
    """
    try:
        params = request.get_json() or {}
        
        start_lat = params.get('start_lat')
        start_lon = params.get('start_lon')
        end_lat = params.get('end_lat')
        end_lon = params.get('end_lon')
        travel_time = params.get('travel_time_minutes', 30)
        is_sensitive = params.get('is_sensitive_group', False)
        
        if not all([start_lat, start_lon, end_lat, end_lon]):
            return jsonify({
                'error': 'Missing required parameters: start_lat, start_lon, end_lat, end_lon'
            }), 400
        
        # Load latest observations
        data_path = os.path.join(config.DATA_DIR, 'latest.json')
        if not os.path.exists(data_path):
            return jsonify({
                'error': 'No air quality data available. Run /ingest first.'
            }), 404
        
        fused_data = load_json(data_path)
        observations = fused_data['observations']
        
        # Analyze route
        analysis = analyze_route_safety(
            start_lat, start_lon,
            end_lat, end_lon,
            observations,
            travel_time
        )
        
        # Add personalized recommendations
        max_aqi = analysis['statistics']['max_aqi']
        recommendations = get_safety_recommendations(max_aqi, is_sensitive)
        analysis['recommendations'] = recommendations
        
        return jsonify(analysis), 200
        
    except Exception as e:
        print(f"Error in navigation: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({
            'error': str(e)
        }), 500


@app.route('/explainability', methods=['GET'])
def get_explainability():
    """
    Get model explainability metrics including feature importance and uncertainty.
    """
    try:
        import joblib
        import pandas as pd
        import numpy as np
        
        # Load model
        model_path = os.path.join(config.MODELS_DIR, 'model.joblib')
        if not os.path.exists(model_path):
            return jsonify({
                'error': 'No trained model available. Train a model first.'
            }), 404
        
        model = joblib.load(model_path)
        
        # Get feature importance
        from pipeline.explainability import get_tree_feature_importance
        importance = get_tree_feature_importance(model)
        
        # Load latest data for metrics
        data_path = os.path.join(config.DATA_DIR, 'latest.json')
        if os.path.exists(data_path):
            data = load_json(data_path)
            obs = data.get('observations', [])
            
            if len(obs) > 0:
                # Create feature matrix
                df = pd.DataFrame(obs)
                X = df[['lat', 'lon', 'hour', 'no2', 'o3']].fillna(0)
                y = df['pm25_ground'].fillna(df['pm25_satellite_est']).values
                
                # Get predictions with uncertainty
                from pipeline.explainability import calculate_prediction_uncertainty, calculate_model_metrics
                predictions, std_devs = calculate_prediction_uncertainty(model, X)
                
                # Calculate metrics
                metrics = calculate_model_metrics(y, predictions)
                
                # Calculate confidence distribution
                confidences = [get_confidence_level(std, pred) for std, pred in zip(std_devs, predictions)]
                conf_dist = {
                    'high': int(sum(1 for c in confidences if c == 'High')),
                    'medium': int(sum(1 for c in confidences if c == 'Medium')),
                    'low': int(sum(1 for c in confidences if c == 'Low'))
                }
                
                return jsonify({
                    'feature_importance': importance,
                    'metrics': metrics,
                    'uncertainty': {
                        'mean_std_dev': float(np.mean(std_devs)),
                        'median_std_dev': float(np.median(std_devs)),
                        'max_std_dev': float(np.max(std_devs))
                    },
                    'confidence_distribution': conf_dist,
                    'model_type': type(model).__name__
                }), 200
            else:
                # Just return feature importance
                return jsonify({
                    'feature_importance': importance,
                    'model_type': type(model).__name__,
                    'note': 'No data available for full metrics'
                }), 200
        else:
            return jsonify({
                'feature_importance': importance,
                'model_type': type(model).__name__,
                'note': 'No data available for metrics calculation'
            }), 200
            
    except Exception as e:
        print(f"Error in explainability: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({
            'error': str(e)
        }), 500


@app.route('/validation', methods=['GET'])
def get_validation():
    """
    Get model validation metrics comparing predictions to ground truth.
    """
    try:
        from pipeline.validation import generate_validation_report, mock_ground_truth_data
        import pandas as pd
        
        # Load latest predictions
        data_path = os.path.join(config.DATA_DIR, 'latest.json')
        if not os.path.exists(data_path):
            return jsonify({
                'error': 'No data available for validation. Run /ingest first.'
            }), 404
        
        data = load_json(data_path)
        predictions = data.get('observations', [])
        
        if len(predictions) == 0:
            return jsonify({
                'error': 'No predictions available for validation.'
            }), 404
        
        # Convert to expected format
        pred_list = []
        for obs in predictions:
            pred_list.append({
                'lat': obs['lat'],
                'lon': obs['lon'],
                'pm25': obs.get('pm25_ground', obs.get('pm25_satellite_est', 0)),
                'timestamp': datetime.fromisoformat(obs['timestamp']) if isinstance(obs.get('timestamp'), str) else obs.get('timestamp')
            })
        
        # Generate or load ground truth (in demo mode, use mock data)
        # In production, this would fetch from AirNow API
        ground_truth = mock_ground_truth_data(n_stations=5, n_hours=24)
        
        # Generate validation report
        report = generate_validation_report(pred_list, ground_truth, model_name="AirFlow")
        
        return jsonify(report), 200
        
    except Exception as e:
        print(f"Error in validation: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({
            'error': str(e)
        }), 500


@app.route('/weather', methods=['GET'])
def get_weather():
    """
    Get current weather conditions for the region.
    """
    try:
        from pipeline.weather import fetch_weather_grid, get_weather_impact_on_aqi
        
        # Get locations from latest data or use default SF region
        data_path = os.path.join(config.DATA_DIR, 'latest.json')
        if os.path.exists(data_path):
            data = load_json(data_path)
            observations = data.get('observations', [])
            
            # Sample locations for weather grid
            locations = []
            seen = set()
            for obs in observations:
                key = (round(obs['lat'], 2), round(obs['lon'], 2))
                if key not in seen:
                    locations.append({'lat': obs['lat'], 'lon': obs['lon']})
                    seen.add(key)
                if len(locations) >= 10:  # Limit to 10 weather stations
                    break
        else:
            # Default San Francisco region
            locations = [
                {'lat': 37.7749, 'lon': -122.4194},  # SF Downtown
                {'lat': 37.8044, 'lon': -122.2712},  # Oakland
                {'lat': 37.3382, 'lon': -121.8863}   # San Jose
            ]
        
        # Fetch weather for all locations
        weather_grid = fetch_weather_grid(locations)
        
        # Add weather impact analysis for first location
        if weather_grid:
            impact = get_weather_impact_on_aqi(weather_grid[0])
            return jsonify({
                'weather_grid': weather_grid,
                'impact_analysis': impact,
                'timestamp': datetime.utcnow().isoformat()
            }), 200
        else:
            return jsonify({'error': 'No weather data available'}), 404
            
    except Exception as e:
        print(f"Error fetching weather: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@app.route('/route/optimize', methods=['POST'])
def optimize_route():
    """
    Optimize route using A* algorithm with air quality weighting.
    """
    try:
        from route_optimizer import compare_routes
        
        data = request.get_json()
        
        # Validate input
        required = ['start_lat', 'start_lon', 'end_lat', 'end_lon']
        if not all(key in data for key in required):
            return jsonify({'error': f'Missing required fields: {required}'}), 400
        
        start_lat = float(data['start_lat'])
        start_lon = float(data['start_lon'])
        end_lat = float(data['end_lat'])
        end_lon = float(data['end_lon'])
        
        # Load current air quality grid
        data_path = os.path.join(config.DATA_DIR, 'latest.json')
        if not os.path.exists(data_path):
            return jsonify({'error': 'No air quality data available. Run /ingest first.'}), 404
        
        latest_data = load_json(data_path)
        air_quality_grid = latest_data.get('observations', [])
        
        # Compare routes
        result = compare_routes(start_lat, start_lon, end_lat, end_lon, air_quality_grid)
        
        return jsonify(result), 200
        
    except Exception as e:
        print(f"Error in route optimization: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@app.route('/openaq/validate', methods=['GET'])
def validate_with_openaq():
    """
    Validate model predictions against OpenAQ ground truth.
    """
    try:
        from pipeline.openaq import validate_against_openaq
        
        # Get coordinates from query params or use SF default
        lat = float(request.args.get('lat', 37.7749))
        lon = float(request.args.get('lon', -122.4194))
        radius_km = int(request.args.get('radius', 25))
        
        # Load predictions
        data_path = os.path.join(config.DATA_DIR, 'latest.json')
        if not os.path.exists(data_path):
            return jsonify({
                'error': 'No predictions available. Run /ingest first.'
            }), 404
        
        data = load_json(data_path)
        predictions = data.get('observations', [])
        
        # Validate
        result = validate_against_openaq(predictions, lat, lon, radius_km)
        
        return jsonify(result), 200
        
    except Exception as e:
        print(f"Error in OpenAQ validation: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@app.route('/realtime/status', methods=['GET'])
def realtime_status():
    """Get real-time updater status."""
    return jsonify(realtime_updater.get_status()), 200


@app.route('/realtime/start', methods=['POST'])
def start_realtime():
    """Start real-time data updates."""
    try:
        realtime_updater.start()
        return jsonify({
            'ok': True,
            'message': 'Real-time updates started',
            'status': realtime_updater.get_status()
        }), 200
    except Exception as e:
        return jsonify({
            'ok': False,
            'error': str(e)
        }), 500


@app.route('/realtime/stop', methods=['POST'])
def stop_realtime():
    """Stop real-time data updates."""
    try:
        realtime_updater.stop()
        return jsonify({
            'ok': True,
            'message': 'Real-time updates stopped',
            'status': realtime_updater.get_status()
        }), 200
    except Exception as e:
        return jsonify({
            'ok': False,
            'error': str(e)
        }), 500


# WebSocket event handlers
@socketio.on('connect')
def handle_connect():
    """Handle client connection."""
    print(f'Client connected: {request.sid}')
    emit('connection_response', {
        'status': 'connected',
        'message': 'Connected to AirFlow real-time updates',
        'updater_status': realtime_updater.get_status()
    })


@socketio.on('disconnect')
def handle_disconnect():
    """Handle client disconnection."""
    print(f'Client disconnected: {request.sid}')


@socketio.on('request_update')
def handle_update_request():
    """Handle client request for immediate data."""
    data_path = os.path.join(config.DATA_DIR, 'latest.json')
    if os.path.exists(data_path):
        data = load_json(data_path)
        emit('data_snapshot', {
            'observation_count': len(data['observations']),
            'meta': data['meta']
        })
    else:
        emit('error', {'message': 'No data available'})


@app.route('/')
def index():
    """Serve the frontend HTML."""
    return send_from_directory(app.static_folder, 'index.html')


@app.route('/static/<path:path>')
def serve_static(path):
    """Serve static files."""
    return send_from_directory(os.path.join(app.static_folder, 'static'), path)


# Error handlers
@app.errorhandler(404)
def not_found(e):
    return jsonify({'error': 'Not found'}), 404


@app.errorhandler(500)
def server_error(e):
    return jsonify({'error': 'Internal server error'}), 500


if __name__ == '__main__':
    print("=" * 60)
    print("AirFlow API Server Starting (with Real-time Updates)...")
    print("=" * 60)
    print(f"Demo Mode: {config.DEMO_MODE}")
    print(f"Data Directory: {config.DATA_DIR}")
    print(f"Models Directory: {config.MODELS_DIR}")
    print(f"Fusion Radius: {config.FUSION_RADIUS_KM} km")
    print("=" * 60)
    print("\nAPI Endpoints:")
    print("  GET  /health          - Health check")
    print("  POST /ingest          - Run data ingestion pipeline")
    print("  POST /train           - Train prediction model")
    print("  GET  /data/latest     - Get latest fused data")
    print("  GET  /predict?lat=X&lon=Y - Get forecast for location")
    print("  POST /navigate        - Analyze route safety")
    print("  POST /realtime/start  - Start real-time updates")
    print("  POST /realtime/stop   - Stop real-time updates")
    print("  GET  /realtime/status - Get real-time status")
    print("  GET  /                - Frontend UI")
    print("=" * 60)
    print("\nReal-time Features:")
    print("  WebSocket: Connected for live updates")
    print("  Auto-refresh: Every 5 minutes (when started)")
    print("=" * 60)
    
    # Run server with SocketIO support
    socketio.run(
        app,
        host='0.0.0.0',
        port=5000,
        debug=config.FLASK_DEBUG,
        use_reloader=False,  # Disable reloader to avoid duplicate updater threads
        allow_unsafe_werkzeug=True  # Allow for development (use gunicorn in production)
    )
