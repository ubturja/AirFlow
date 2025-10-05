"""
Route optimization using A* algorithm with air quality weighting.
Finds cleanest path between two points considering PM2.5 exposure.
"""
import numpy as np
import heapq
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass, field
import math


@dataclass(order=True)
class Node:
    """Node for A* pathfinding with air quality cost."""
    f_score: float
    lat: float = field(compare=False)
    lon: float = field(compare=False)
    g_score: float = field(compare=False)
    h_score: float = field(compare=False)
    parent: Optional['Node'] = field(default=None, compare=False)
    pm25: float = field(default=0, compare=False)


def haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    Calculate haversine distance between two points in kilometers.
    
    Args:
        lat1, lon1: First point
        lat2, lon2: Second point
    
    Returns:
        Distance in kilometers
    """
    R = 6371  # Earth radius in km
    
    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    
    a = math.sin(dlat/2)**2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(dlon/2)**2
    c = 2 * math.asin(math.sqrt(a))
    
    return R * c


def get_pm25_at_location(lat: float, lon: float, air_quality_grid: List[Dict]) -> float:
    """
    Get PM2.5 value at a specific location using inverse distance weighting.
    
    Args:
        lat, lon: Location coordinates
        air_quality_grid: List of observations with lat, lon, pm25
    
    Returns:
        Interpolated PM2.5 value
    """
    if not air_quality_grid:
        return 10.0  # Default moderate value
    
    # Find k nearest observations
    k = 5
    distances = []
    for obs in air_quality_grid:
        dist = haversine_distance(lat, lon, obs['lat'], obs['lon'])
        distances.append((dist, obs.get('pm25', obs.get('pm25_ground', 10))))
    
    distances.sort(key=lambda x: x[0])
    nearest = distances[:k]
    
    # Inverse distance weighting
    if nearest[0][0] < 0.01:  # Very close to a point
        return nearest[0][1]
    
    weights = [1 / (d + 0.001) for d, _ in nearest]
    weighted_sum = sum(w * pm25 for w, (_, pm25) in zip(weights, nearest))
    total_weight = sum(weights)
    
    return weighted_sum / total_weight


def calculate_route_cost(distance_km: float, pm25: float, 
                         alpha: float = 0.7, beta: float = 0.3) -> float:
    """
    Calculate route segment cost balancing distance and air quality.
    
    Args:
        distance_km: Distance in kilometers
        pm25: PM2.5 concentration in µg/m³
        alpha: Weight for distance (0-1)
        beta: Weight for air quality (0-1), should sum with alpha to 1
    
    Returns:
        Combined cost value
    """
    # Normalize PM2.5 (0-50 scale, where 50+ is unhealthy)
    pm25_normalized = min(pm25 / 50.0, 2.0)
    
    # Combined cost: alpha * distance + beta * PM2.5 penalty
    cost = alpha * distance_km + beta * distance_km * pm25_normalized
    
    return cost


def find_cleanest_route(start_lat: float, start_lon: float,
                       end_lat: float, end_lon: float,
                       air_quality_grid: List[Dict],
                       grid_resolution: float = 0.005,
                       optimization: str = 'balanced') -> Dict:
    """
    Find cleanest route using A* algorithm with air quality weighting.
    
    Args:
        start_lat, start_lon: Start coordinates
        end_lat, end_lon: End coordinates
        air_quality_grid: List of PM2.5 observations
        grid_resolution: Grid spacing in degrees (~0.5km at mid-latitudes)
        optimization: 'shortest', 'cleanest', or 'balanced'
    
    Returns:
        Dictionary with route path, metrics, and comparison
    """
    # Set cost weights based on optimization mode
    if optimization == 'shortest':
        alpha, beta = 0.95, 0.05
    elif optimization == 'cleanest':
        alpha, beta = 0.3, 0.7
    else:  # balanced
        alpha, beta = 0.6, 0.4
    
    # Initialize open and closed sets
    start_node = Node(
        f_score=0,
        lat=start_lat,
        lon=start_lon,
        g_score=0,
        h_score=haversine_distance(start_lat, start_lon, end_lat, end_lon),
        pm25=get_pm25_at_location(start_lat, start_lon, air_quality_grid)
    )
    start_node.f_score = start_node.g_score + start_node.h_score
    
    open_set = [start_node]
    closed_set = set()
    
    # Node tracking
    best_nodes = {}  # (lat, lon) -> Node
    best_nodes[(start_lat, start_lon)] = start_node
    
    max_iterations = 1000
    iterations = 0
    
    while open_set and iterations < max_iterations:
        iterations += 1
        
        # Get node with lowest f_score
        current = heapq.heappop(open_set)
        current_key = (round(current.lat, 4), round(current.lon, 4))
        
        # Check if reached goal
        if haversine_distance(current.lat, current.lon, end_lat, end_lon) < grid_resolution:
            # Reconstruct path
            path = []
            node = current
            total_distance = 0
            total_pm25_exposure = 0
            
            while node:
                path.append({
                    'lat': node.lat,
                    'lon': node.lon,
                    'pm25': node.pm25
                })
                if node.parent:
                    segment_dist = haversine_distance(node.lat, node.lon, node.parent.lat, node.parent.lon)
                    total_distance += segment_dist
                    total_pm25_exposure += node.pm25 * segment_dist
                node = node.parent
            
            path.reverse()
            
            # Calculate metrics
            avg_pm25 = total_pm25_exposure / total_distance if total_distance > 0 else 0
            
            return {
                'path': path,
                'total_distance_km': round(total_distance, 2),
                'avg_pm25': round(avg_pm25, 2),
                'total_pm25_exposure': round(total_pm25_exposure, 2),
                'optimization': optimization,
                'waypoints': len(path),
                'success': True
            }
        
        closed_set.add(current_key)
        
        # Generate neighbors (8 directions)
        directions = [
            (grid_resolution, 0), (-grid_resolution, 0),
            (0, grid_resolution), (0, -grid_resolution),
            (grid_resolution, grid_resolution), (-grid_resolution, -grid_resolution),
            (grid_resolution, -grid_resolution), (-grid_resolution, grid_resolution)
        ]
        
        for dlat, dlon in directions:
            neighbor_lat = current.lat + dlat
            neighbor_lon = current.lon + dlon
            neighbor_key = (round(neighbor_lat, 4), round(neighbor_lon, 4))
            
            if neighbor_key in closed_set:
                continue
            
            # Calculate costs
            distance = haversine_distance(current.lat, current.lon, neighbor_lat, neighbor_lon)
            pm25 = get_pm25_at_location(neighbor_lat, neighbor_lon, air_quality_grid)
            
            g_score = current.g_score + calculate_route_cost(distance, pm25, alpha, beta)
            h_score = haversine_distance(neighbor_lat, neighbor_lon, end_lat, end_lon)
            f_score = g_score + h_score
            
            # Check if this path to neighbor is better
            if neighbor_key in best_nodes:
                if g_score >= best_nodes[neighbor_key].g_score:
                    continue
            
            # Create neighbor node
            neighbor = Node(
                f_score=f_score,
                lat=neighbor_lat,
                lon=neighbor_lon,
                g_score=g_score,
                h_score=h_score,
                parent=current,
                pm25=pm25
            )
            
            best_nodes[neighbor_key] = neighbor
            heapq.heappush(open_set, neighbor)
    
    # No path found, return direct line
    direct_distance = haversine_distance(start_lat, start_lon, end_lat, end_lon)
    avg_pm25 = get_pm25_at_location((start_lat + end_lat)/2, (start_lon + end_lon)/2, air_quality_grid)
    
    return {
        'path': [
            {'lat': start_lat, 'lon': start_lon, 'pm25': get_pm25_at_location(start_lat, start_lon, air_quality_grid)},
            {'lat': end_lat, 'lon': end_lon, 'pm25': get_pm25_at_location(end_lat, end_lon, air_quality_grid)}
        ],
        'total_distance_km': round(direct_distance, 2),
        'avg_pm25': round(avg_pm25, 2),
        'total_pm25_exposure': round(avg_pm25 * direct_distance, 2),
        'optimization': 'direct',
        'waypoints': 2,
        'success': False,
        'note': 'A* search did not converge, returning direct path'
    }


def compare_routes(start_lat: float, start_lon: float,
                  end_lat: float, end_lon: float,
                  air_quality_grid: List[Dict]) -> Dict:
    """
    Compare shortest vs cleanest vs balanced routes.
    
    Args:
        start_lat, start_lon: Start coordinates
        end_lat, end_lon: End coordinates
        air_quality_grid: PM2.5 observations
    
    Returns:
        Comparison of all three route options
    """
    # Calculate all three routes
    shortest = find_cleanest_route(start_lat, start_lon, end_lat, end_lon, 
                                   air_quality_grid, optimization='shortest')
    cleanest = find_cleanest_route(start_lat, start_lon, end_lat, end_lon,
                                   air_quality_grid, optimization='cleanest')
    balanced = find_cleanest_route(start_lat, start_lon, end_lat, end_lon,
                                   air_quality_grid, optimization='balanced')
    
    # Calculate improvements
    if shortest['total_distance_km'] > 0:
        cleanest_distance_diff = ((cleanest['total_distance_km'] - shortest['total_distance_km']) 
                                 / shortest['total_distance_km'] * 100)
        balanced_distance_diff = ((balanced['total_distance_km'] - shortest['total_distance_km']) 
                                 / shortest['total_distance_km'] * 100)
    else:
        cleanest_distance_diff = 0
        balanced_distance_diff = 0
    
    if shortest['avg_pm25'] > 0:
        cleanest_pm25_improvement = ((shortest['avg_pm25'] - cleanest['avg_pm25']) 
                                     / shortest['avg_pm25'] * 100)
        balanced_pm25_improvement = ((shortest['avg_pm25'] - balanced['avg_pm25']) 
                                     / shortest['avg_pm25'] * 100)
    else:
        cleanest_pm25_improvement = 0
        balanced_pm25_improvement = 0
    
    # Determine recommended route
    if cleanest_pm25_improvement > 15 and cleanest_distance_diff < 25:
        recommended = 'cleanest'
        reason = f"Cleanest route reduces PM2.5 exposure by {cleanest_pm25_improvement:.0f}% with only {cleanest_distance_diff:.0f}% longer distance"
    elif balanced_pm25_improvement > 10 and balanced_distance_diff < 15:
        recommended = 'balanced'
        reason = f"Balanced route reduces PM2.5 exposure by {balanced_pm25_improvement:.0f}% with only {balanced_distance_diff:.0f}% longer distance"
    else:
        recommended = 'shortest'
        reason = "Shortest route recommended - minimal air quality difference"
    
    return {
        'routes': {
            'shortest': shortest,
            'cleanest': cleanest,
            'balanced': balanced
        },
        'comparison': {
            'cleanest_vs_shortest': {
                'distance_diff_pct': round(cleanest_distance_diff, 1),
                'pm25_improvement_pct': round(cleanest_pm25_improvement, 1),
                'time_diff_minutes': round(cleanest_distance_diff * 0.8, 1)  # Assume 50 km/h avg
            },
            'balanced_vs_shortest': {
                'distance_diff_pct': round(balanced_distance_diff, 1),
                'pm25_improvement_pct': round(balanced_pm25_improvement, 1),
                'time_diff_minutes': round(balanced_distance_diff * 0.8, 1)
            }
        },
        'recommended': recommended,
        'reason': reason
    }


if __name__ == '__main__':
    # Test route optimization
    print("Route Optimization Module (A* Algorithm)")
    print("=" * 60)
    
    # Mock air quality grid
    air_quality_grid = [
        {'lat': 37.77, 'lon': -122.42, 'pm25': 25},
        {'lat': 37.78, 'lon': -122.41, 'pm25': 15},
        {'lat': 37.79, 'lon': -122.43, 'pm25': 35},
        {'lat': 37.76, 'lon': -122.40, 'pm25': 12},
        {'lat': 37.75, 'lon': -122.44, 'pm25': 18}
    ]
    
    # Test route comparison
    result = compare_routes(37.77, -122.42, 37.79, -122.40, air_quality_grid)
    
    print(f"\n✅ Route Comparison Results:")
    print(f"\n  Shortest Route:")
    print(f"    Distance: {result['routes']['shortest']['total_distance_km']} km")
    print(f"    Avg PM2.5: {result['routes']['shortest']['avg_pm25']} µg/m³")
    
    print(f"\n  Cleanest Route:")
    print(f"    Distance: {result['routes']['cleanest']['total_distance_km']} km (+{result['comparison']['cleanest_vs_shortest']['distance_diff_pct']}%)")
    print(f"    Avg PM2.5: {result['routes']['cleanest']['avg_pm25']} µg/m³ (-{result['comparison']['cleanest_vs_shortest']['pm25_improvement_pct']}%)")
    
    print(f"\n  Recommended: {result['recommended']}")
    print(f"  Reason: {result['reason']}")
