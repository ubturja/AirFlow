"""
Model training module for air quality prediction.
Trains ML model on fused satellite + ground data.
"""
import os
import json
import joblib
import numpy as np
import pandas as pd
from datetime import datetime
from typing import Dict, Optional, Tuple
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.dummy import DummyRegressor
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_squared_error, r2_score, mean_absolute_error


def load_fused_data(json_path: str) -> pd.DataFrame:
    """
    Load and prepare fused data for training.
    
    Args:
        json_path: Path to fused data JSON
    
    Returns:
        DataFrame with features ready for training
    """
    with open(json_path, 'r') as f:
        data = json.load(f)
    
    observations = data['observations']
    if not observations:
        raise ValueError("No observations in fused data")
    
    df = pd.DataFrame(observations)
    
    # Convert timestamp to datetime
    df['timestamp'] = pd.to_datetime(df['timestamp'])
    
    # Add time-based features
    df['hour_of_day'] = df['timestamp'].dt.hour
    df['day_of_week'] = df['timestamp'].dt.dayofweek
    
    # Add sin/cos encoding for cyclic features
    df['hour_sin'] = np.sin(2 * np.pi * df['hour_of_day'] / 24)
    df['hour_cos'] = np.cos(2 * np.pi * df['hour_of_day'] / 24)
    
    return df


def prepare_training_data(df: pd.DataFrame, 
                         target_col: str = 'pm25_ground') -> Tuple[np.ndarray, np.ndarray, list]:
    """
    Prepare features and target for model training.
    
    Args:
        df: DataFrame with fused observations
        target_col: Name of target column
    
    Returns:
        X (features), y (target), feature_names
    """
    # Define feature columns
    feature_cols = [
        'no2',           # Satellite NO2
        'o3',            # Satellite O3
        'pm25_satellite_est',  # Satellite PM2.5 estimate
        'lat',           # Spatial features
        'lon',
        'hour_sin',      # Time features
        'hour_cos',
        'cloud_fraction'
    ]
    
    # Filter rows with valid target values
    valid_mask = df[target_col].notna()
    df_valid = df[valid_mask].copy()
    
    if len(df_valid) == 0:
        raise ValueError(f"No valid {target_col} values found")
    
    # Extract features and target
    X = df_valid[feature_cols].values
    y = df_valid[target_col].values
    
    return X, y, feature_cols


def train_baseline(fused_data_path: str, 
                  model_output_path: str,
                  model_type: str = 'auto',
                  test_size: float = 0.2,
                  random_state: int = 42) -> Dict:
    """
    Train a baseline prediction model.
    
    Model selection:
    - 'auto': Automatically choose based on data size
    - 'rf': Random Forest (best for sufficient data)
    - 'linear': Linear Regression (fast, interpretable)
    - 'dummy': Dummy regressor (mean baseline)
    
    Args:
        fused_data_path: Path to fused data JSON
        model_output_path: Path to save trained model
        model_type: Type of model to train
        test_size: Fraction of data for testing
        random_state: Random seed
    
    Returns:
        Dictionary with training results and metrics
    """
    print(f"Loading data from {fused_data_path}...")
    df = load_fused_data(fused_data_path)
    
    print(f"Loaded {len(df)} observations")
    
    # Prepare training data
    try:
        X, y, feature_names = prepare_training_data(df)
    except ValueError as e:
        print(f"Error preparing data: {e}")
        # Fall back to dummy model
        print("Creating dummy model (mean predictor)")
        model = DummyRegressor(strategy='mean')
        model.fit([[0]], [df['pm25_satellite_est'].mean()])
        
        # Save model
        model_info = {
            'model': model,
            'model_type': 'dummy',
            'feature_names': [],
            'training_samples': 0,
            'trained_at': datetime.utcnow().isoformat()
        }
        joblib.dump(model_info, model_output_path)
        
        return {
            'model_type': 'dummy',
            'model_path': model_output_path,
            'training_samples': 0,
            'message': 'Insufficient valid data, using dummy model'
        }
    
    print(f"Training samples: {len(X)}, Features: {len(feature_names)}")
    
    # Auto-select model based on data size
    if model_type == 'auto':
        if len(X) < 50:
            model_type = 'linear'
            print("Few samples, using Linear Regression")
        else:
            model_type = 'rf'
            print("Sufficient samples, using Random Forest")
    
    # Split data
    if len(X) > 10:
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=test_size, random_state=random_state
        )
    else:
        # Too few samples for splitting
        X_train, X_test = X, X
        y_train, y_test = y, y
    
    # Train model
    if model_type == 'rf':
        model = RandomForestRegressor(
            n_estimators=100,
            max_depth=10,
            min_samples_split=5,
            random_state=random_state,
            n_jobs=-1
        )
    elif model_type == 'linear':
        model = LinearRegression()
    else:  # dummy
        model = DummyRegressor(strategy='mean')
    
    print(f"Training {model_type} model...")
    model.fit(X_train, y_train)
    
    # Evaluate
    y_pred_train = model.predict(X_train)
    y_pred_test = model.predict(X_test)
    
    metrics = {
        'train': {
            'rmse': float(np.sqrt(mean_squared_error(y_train, y_pred_train))),
            'mae': float(mean_absolute_error(y_train, y_pred_train)),
            'r2': float(r2_score(y_train, y_pred_train))
        },
        'test': {
            'rmse': float(np.sqrt(mean_squared_error(y_test, y_pred_test))),
            'mae': float(mean_absolute_error(y_test, y_pred_test)),
            'r2': float(r2_score(y_test, y_pred_test))
        }
    }
    
    print(f"Training RMSE: {metrics['train']['rmse']:.2f}")
    print(f"Test RMSE: {metrics['test']['rmse']:.2f}")
    print(f"Test R²: {metrics['test']['r2']:.3f}")
    
    # Feature importance (if available)
    feature_importance = {}
    if hasattr(model, 'feature_importances_'):
        for name, importance in zip(feature_names, model.feature_importances_):
            feature_importance[name] = float(importance)
        print("\nFeature importance:")
        for name, imp in sorted(feature_importance.items(), key=lambda x: x[1], reverse=True):
            print(f"  {name}: {imp:.3f}")
    
    # Save model with metadata
    model_info = {
        'model': model,
        'model_type': model_type,
        'feature_names': feature_names,
        'metrics': metrics,
        'feature_importance': feature_importance,
        'training_samples': len(X_train),
        'test_samples': len(X_test),
        'trained_at': datetime.utcnow().isoformat()
    }
    
    joblib.dump(model_info, model_output_path)
    print(f"\nModel saved to {model_output_path}")
    
    return {
        'model_type': model_type,
        'model_path': model_output_path,
        'training_samples': len(X_train),
        'test_samples': len(X_test),
        'metrics': metrics,
        'feature_importance': feature_importance
    }


def load_model(model_path: str) -> Dict:
    """
    Load a trained model.
    
    Args:
        model_path: Path to saved model
    
    Returns:
        Model info dictionary
    """
    if not os.path.exists(model_path):
        raise FileNotFoundError(f"Model not found at {model_path}")
    
    return joblib.load(model_path)


def predict(model_info: Dict, 
           features: Dict) -> float:
    """
    Make a prediction using the trained model.
    
    Args:
        model_info: Loaded model info dict
        features: Dictionary of feature values
    
    Returns:
        Predicted PM2.5 value
    """
    model = model_info['model']
    feature_names = model_info['feature_names']
    
    # Handle dummy model
    if model_info['model_type'] == 'dummy':
        return model.predict([[0]])[0]
    
    # Prepare feature vector
    X = []
    for fname in feature_names:
        X.append(features.get(fname, 0))
    
    X = np.array([X])
    prediction = model.predict(X)[0]
    
    return float(max(0, prediction))  # Ensure non-negative


if __name__ == '__main__':
    # Demo: train model on sample data
    import sys
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    
    from config import config
    
    fused_data_path = os.path.join(config.DATA_DIR, 'latest.json')
    model_path = os.path.join(config.MODELS_DIR, 'model.joblib')
    
    if not os.path.exists(fused_data_path):
        print("No fused data found. Run fuse.py first.")
        sys.exit(1)
    
    results = train_baseline(fused_data_path, model_path)
    
    print("\n" + "="*50)
    print("Training complete!")
    print(f"Model type: {results['model_type']}")
    print(f"Model saved to: {results['model_path']}")
