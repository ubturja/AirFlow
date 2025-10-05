"""
Test suite for AirFlow API endpoints.
Run with: pytest tests/
"""
import pytest
import json
import os
import sys

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))

from app import app
from config import config


@pytest.fixture
def client():
    """Create a test client for the Flask app."""
    app.config['TESTING'] = True
    with app.test_client() as client:
        yield client


def test_health(client):
    """Test health check endpoint."""
    response = client.get('/health')
    assert response.status_code == 200
    
    data = json.loads(response.data)
    assert data['status'] == 'ok'


def test_ingest(client):
    """Test data ingestion endpoint."""
    response = client.post(
        '/ingest',
        data=json.dumps({
            'center': [37.7749, -122.4194],
            'hours': 6,
            'n_stations': 5
        }),
        content_type='application/json'
    )
    
    assert response.status_code == 200
    
    data = json.loads(response.data)
    assert data['ok'] is True
    assert 'records' in data
    assert data['records'] > 0
    
    # Verify output file was created
    output_file = os.path.join(config.DATA_DIR, 'latest.json')
    assert os.path.exists(output_file)


def test_data_latest(client):
    """Test getting latest data endpoint."""
    # First run ingestion
    client.post(
        '/ingest',
        data=json.dumps({'hours': 6, 'n_stations': 5}),
        content_type='application/json'
    )
    
    # Then get latest data
    response = client.get('/data/latest')
    assert response.status_code == 200
    
    data = json.loads(response.data)
    assert 'observations' in data
    assert 'meta' in data
    assert len(data['observations']) > 0


def test_train(client):
    """Test model training endpoint."""
    # First run ingestion to generate data
    client.post(
        '/ingest',
        data=json.dumps({'hours': 12, 'n_stations': 5}),
        content_type='application/json'
    )
    
    # Then train model
    response = client.post(
        '/train',
        data=json.dumps({'model_type': 'auto'}),
        content_type='application/json'
    )
    
    assert response.status_code == 200
    
    data = json.loads(response.data)
    assert data['ok'] is True
    assert 'model_path' in data
    assert 'model_type' in data
    
    # Verify model file was created
    model_file = os.path.join(config.MODELS_DIR, 'model.joblib')
    assert os.path.exists(model_file)


def test_predict(client):
    """Test prediction endpoint."""
    # Setup: ingest data and train model
    client.post(
        '/ingest',
        data=json.dumps({'hours': 12, 'n_stations': 5}),
        content_type='application/json'
    )
    
    client.post(
        '/train',
        data=json.dumps({'model_type': 'auto'}),
        content_type='application/json'
    )
    
    # Test prediction
    response = client.get('/predict?lat=37.7749&lon=-122.4194')
    assert response.status_code == 200
    
    data = json.loads(response.data)
    assert 'forecast' in data
    assert len(data['forecast']) == 6  # 6-hour forecast
    
    # Verify forecast structure
    for item in data['forecast']:
        assert 'hour' in item
        assert 'pm25' in item
        assert 'aqi' in item
        assert 'category' in item
        assert item['pm25'] >= 0
        assert item['aqi'] >= 0


def test_predict_missing_params(client):
    """Test prediction with missing parameters."""
    response = client.get('/predict')
    assert response.status_code == 400
    
    data = json.loads(response.data)
    assert 'error' in data


def test_predict_no_model(client):
    """Test prediction when no model is trained."""
    # Clean up any existing model
    model_file = os.path.join(config.MODELS_DIR, 'model.joblib')
    if os.path.exists(model_file):
        os.remove(model_file)
    
    response = client.get('/predict?lat=37.7749&lon=-122.4194')
    assert response.status_code == 404
    
    data = json.loads(response.data)
    assert 'error' in data


def test_frontend_index(client):
    """Test that frontend index is served."""
    response = client.get('/')
    assert response.status_code == 200
    assert b'AirFlow' in response.data


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
