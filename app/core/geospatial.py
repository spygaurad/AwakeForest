from typing import Tuple, Optional, Dict, Any
from shapely.geometry import box, shape, mapping
from shapely.ops import transform
from pyproj import Transformer, CRS
import json

def transform_crs(
    geometry: Dict[str, Any],
    source_crs: str,
    target_crs: str = "EPSG:4326"
) -> Dict[str, Any]:
    """
    Transform geometry from source CRS to target CRS
    
    Args:
        geometry: GeoJSON geometry dict
        source_crs: Source EPSG code (e.g., "EPSG:32618")
        target_crs: Target EPSG code (default: "EPSG:4326")
    
    Returns:
        Transformed GeoJSON geometry
    """
    if source_crs == target_crs:
        return geometry
    
    transformer = Transformer.from_crs(source_crs, target_crs, always_xy=True)
    geom = shape(geometry)
    transformed_geom = transform(transformer.transform, geom)
    
    return mapping(transformed_geom)


def create_bbox_polygon(
    minx: float,
    miny: float,
    maxx: float,
    maxy: float,
    crs: str = "EPSG:4326"
) -> Dict[str, Any]:
    """
    Create a bounding box polygon in GeoJSON format
    
    Args:
        minx, miny, maxx, maxy: Bounding box coordinates
        crs: Coordinate reference system
    
    Returns:
        GeoJSON polygon
    """
    bbox_geom = box(minx, miny, maxx, maxy)
    return mapping(bbox_geom)


def validate_crs(crs_string: str) -> bool:
    """
    Validate if a CRS string is valid
    
    Args:
        crs_string: CRS string (e.g., "EPSG:4326")
    
    Returns:
        True if valid, False otherwise
    """
    try:
        CRS.from_string(crs_string)
        return True
    except Exception:
        return False


def get_geometry_bounds(geometry: Dict[str, Any]) -> Tuple[float, float, float, float]:
    """
    Get bounding box of a geometry
    
    Args:
        geometry: GeoJSON geometry dict
    
    Returns:
        Tuple of (minx, miny, maxx, maxy)
    """
    geom = shape(geometry)
    return geom.bounds


def geometry_to_wkt(geometry: Dict[str, Any]) -> str:
    """
    Convert GeoJSON geometry to WKT (Well-Known Text)
    
    Args:
        geometry: GeoJSON geometry dict
    
    Returns:
        WKT string
    """
    geom = shape(geometry)
    return geom.wkt


def wkt_to_geometry(wkt: str) -> Dict[str, Any]:
    """
    Convert WKT to GeoJSON geometry
    
    Args:
        wkt: WKT string
    
    Returns:
        GeoJSON geometry dict
    """
    from shapely import wkt as shapely_wkt
    geom = shapely_wkt.loads(wkt)
    return mapping(geom)


def simplify_geometry(
    geometry: Dict[str, Any],
    tolerance: float = 0.0001
) -> Dict[str, Any]:
    """
    Simplify a geometry using Douglas-Peucker algorithm
    
    Args:
        geometry: GeoJSON geometry dict
        tolerance: Simplification tolerance
    
    Returns:
        Simplified GeoJSON geometry
    """
    geom = shape(geometry)
    simplified = geom.simplify(tolerance, preserve_topology=True)
    return mapping(simplified)


def calculate_area(geometry: Dict[str, Any], crs: str = "EPSG:4326") -> float:
    """
    Calculate area of a polygon geometry
    
    Args:
        geometry: GeoJSON geometry dict
        crs: Coordinate reference system
    
    Returns:
        Area in square meters (if projected) or square degrees (if geographic)
    """
    geom = shape(geometry)
    
    # If in geographic coordinates (EPSG:4326), need to project first
    if crs == "EPSG:4326":
        # Use Web Mercator for approximate area calculation
        transformer = Transformer.from_crs("EPSG:4326", "EPSG:3857", always_xy=True)
        projected_geom = transform(transformer.transform, geom)
        return projected_geom.area
    
    return geom.area


def validate_geometry(geometry: Dict[str, Any]) -> bool:
    """
    Validate if a geometry is valid
    
    Args:
        geometry: GeoJSON geometry dict
    
    Returns:
        True if valid, False otherwise
    """
    try:
        geom = shape(geometry)
        return geom.is_valid
    except Exception:
        return False