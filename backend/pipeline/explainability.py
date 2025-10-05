"""
Model explainability and uncertainty quantification module.
Provides feature importance, prediction intervals, and confidence metrics.
"""
import numpy as np
import pandas as pd
from typing import Dict, List, Tuple, Optional
import joblib
from sklearn.ensemble import RandomForestRegressor
from sklearn.inspection import permutation_importance


def calculate_feature_importance(model, X: pd.DataFrame, y: np.ndarray, 
                                 feature_names: List[str]) -> Dict[str, float]:
    """
    Calculate feature importance using permutation importance.
    More reliable than tree-based importance for understanding true feature impact.
    
    Args:
        model: Trained model
        X: Feature matrix
        y: Target values
        feature_names: List of feature names
    
    Returns:
        Dictionary of feature names to importance scores
    """
    # Calculate permutation importance
    perm_importance = permutation_importance(
        model, X, y, 
        n_repeats=10,
        random_state=42,
        n_jobs=-1
    )
    
    # Create importance dictionary
    importance_dict = {}
    for i, name in enumerate(feature_names):
        importance_dict[name] = float(perm_importance.importances_mean[i])
    
    # Normalize to sum to 1.0
    total = sum(importance_dict.values())
    if total > 0:
        importance_dict = {k: v/total for k, v in importance_dict.items()}
    
    # Sort by importance
    importance_dict = dict(sorted(importance_dict.items(), key=lambda x: x[1], reverse=True))
    
    return importance_dict


def get_tree_feature_importance(model) -> Dict[str, float]:
    """
    Get feature importance from tree-based model (faster, less accurate).
    
    Args:
        model: Trained Random Forest or tree-based model
    
    Returns:
        Dictionary of feature importance
    """
    if not hasattr(model, 'feature_importances_'):
        return {}
    
    feature_names = ['lat', 'lon', 'hour', 'no2', 'o3']
    importances = model.feature_importances_
    
    importance_dict = {name: float(imp) for name, imp in zip(feature_names, importances)}
    importance_dict = dict(sorted(importance_dict.items(), key=lambda x: x[1], reverse=True))
    
    return importance_dict


def calculate_prediction_uncertainty(model, X: pd.DataFrame, 
                                     method: str = 'forest') -> Tuple[np.ndarray, np.ndarray]:
    """
    Calculate prediction uncertainty/confidence intervals.
    
    Args:
        model: Trained model
        X: Feature matrix
        method: 'forest' for Random Forest variance, 'bootstrap' for bootstrap CI
    
    Returns:
        Tuple of (predictions, standard_deviations)
    """
    if method == 'forest' and isinstance(model, RandomForestRegressor):
        # Use tree predictions to estimate uncertainty
        tree_predictions = np.array([tree.predict(X) for tree in model.estimators_])
        predictions = tree_predictions.mean(axis=0)
        std_devs = tree_predictions.std(axis=0)
        return predictions, std_devs
    else:
        # Fallback: use model prediction with estimated uncertainty
        predictions = model.predict(X)
        # Estimate uncertainty as 10% of prediction (conservative)
        std_devs = predictions * 0.10
        return predictions, std_devs


def get_confidence_level(std_dev: float, prediction: float) -> str:
    """
    Classify prediction confidence based on standard deviation.
    
    Args:
        std_dev: Standard deviation of prediction
        prediction: Predicted value
    
    Returns:
        Confidence level: 'High', 'Medium', or 'Low'
    """
    # Calculate coefficient of variation
    if prediction > 0:
        cv = std_dev / prediction
    else:
        cv = 1.0
    
    if cv < 0.15:
        return 'High'
    elif cv < 0.30:
        return 'Medium'
    else:
        return 'Low'


def calculate_model_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, float]:
    """
    Calculate comprehensive model evaluation metrics.
    
    Args:
        y_true: True values
        y_pred: Predicted values
    
    Returns:
        Dictionary of metrics (RMSE, MAE, R², MAPE, etc.)
    """
    from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score
    
    # Remove any NaN values
    mask = ~(np.isnan(y_true) | np.isnan(y_pred))
    y_true = y_true[mask]
    y_pred = y_pred[mask]
    
    if len(y_true) == 0:
        return {
            'rmse': 0.0,
            'mae': 0.0,
            'r2': 0.0,
            'mape': 0.0,
            'mbe': 0.0
        }
    
    # Core metrics
    rmse = float(np.sqrt(mean_squared_error(y_true, y_pred)))
    mae = float(mean_absolute_error(y_true, y_pred))
    r2 = float(r2_score(y_true, y_pred))
    
    # Mean Absolute Percentage Error
    mape = float(np.mean(np.abs((y_true - y_pred) / np.maximum(y_true, 1e-6))) * 100)
    
    # Mean Bias Error (systematic over/under-prediction)
    mbe = float(np.mean(y_pred - y_true))
    
    return {
        'rmse': round(rmse, 2),
        'mae': round(mae, 2),
        'r2': round(r2, 3),
        'mape': round(mape, 1),
        'mbe': round(mbe, 2),
        'n_samples': len(y_true)
    }


def generate_explainability_report(model_path: str, X: pd.DataFrame, 
                                   y: np.ndarray) -> Dict:
    """
    Generate comprehensive explainability report for trained model.
    
    Args:
        model_path: Path to saved model
        X: Feature matrix
        y: Target values
    
    Returns:
        Dictionary containing all explainability metrics
    """
    # Load model
    model = joblib.load(model_path)
    
    # Get predictions
    y_pred = model.predict(X)
    
    # Calculate metrics
    metrics = calculate_model_metrics(y, y_pred)
    
    # Feature importance
    feature_importance = get_tree_feature_importance(model)
    
    # Prediction uncertainty
    predictions, std_devs = calculate_prediction_uncertainty(model, X)
    mean_uncertainty = float(np.mean(std_devs))
    median_uncertainty = float(np.median(std_devs))
    
    # Generate report
    report = {
        'model_type': type(model).__name__,
        'metrics': metrics,
        'feature_importance': feature_importance,
        'uncertainty': {
            'mean_std_dev': round(mean_uncertainty, 2),
            'median_std_dev': round(median_uncertainty, 2),
            'min_std_dev': round(float(np.min(std_devs)), 2),
            'max_std_dev': round(float(np.max(std_devs)), 2)
        },
        'confidence_distribution': {
            'high': int(np.sum([get_confidence_level(std, pred) == 'High' 
                               for std, pred in zip(std_devs, predictions)])),
            'medium': int(np.sum([get_confidence_level(std, pred) == 'Medium' 
                                 for std, pred in zip(std_devs, predictions)])),
            'low': int(np.sum([get_confidence_level(std, pred) == 'Low' 
                              for std, pred in zip(std_devs, predictions)]))
        }
    }
    
    return report


def create_validation_split(X: pd.DataFrame, y: np.ndarray, 
                            test_size: float = 0.2) -> Tuple:
    """
    Create temporal validation split (last 20% of data for testing).
    
    Args:
        X: Feature matrix
        y: Target values
        test_size: Fraction of data for testing
    
    Returns:
        Tuple of (X_train, X_test, y_train, y_test)
    """
    split_idx = int(len(X) * (1 - test_size))
    
    X_train = X[:split_idx]
    X_test = X[split_idx:]
    y_train = y[:split_idx]
    y_test = y[split_idx:]
    
    return X_train, X_test, y_train, y_test


if __name__ == '__main__':
    # Example usage
    print("Model Explainability & Uncertainty Module")
    print("=" * 50)
    
    # Demo with synthetic data
    np.random.seed(42)
    X = pd.DataFrame({
        'lat': np.random.uniform(37.5, 38.0, 100),
        'lon': np.random.uniform(-122.5, -122.0, 100),
        'hour': np.random.randint(0, 24, 100),
        'no2': np.random.uniform(0, 50, 100),
        'o3': np.random.uniform(0, 100, 100)
    })
    y = np.random.uniform(0, 50, 100)
    
    # Train simple model
    model = RandomForestRegressor(n_estimators=10, random_state=42)
    model.fit(X, y)
    
    # Get importance
    importance = get_tree_feature_importance(model)
    print("\nFeature Importance:")
    for feat, imp in importance.items():
        print(f"  {feat}: {imp:.3f} ({imp*100:.1f}%)")
    
    # Get uncertainty
    preds, stds = calculate_prediction_uncertainty(model, X)
    print(f"\nMean Uncertainty: {np.mean(stds):.2f} µg/m³")
    
    # Calculate metrics
    metrics = calculate_model_metrics(y, preds)
    print(f"\nModel Metrics:")
    for metric, value in metrics.items():
        print(f"  {metric}: {value}")
