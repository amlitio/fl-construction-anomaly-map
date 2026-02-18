from typing import Tuple

def parse_bbox(bbox: str) -> Tuple[float,float,float,float]:
    parts = [p.strip() for p in bbox.split(",")]
    if len(parts) != 4:
        raise ValueError("bbox must be minLon,minLat,maxLon,maxLat")
    minx, miny, maxx, maxy = map(float, parts)
    return minx, miny, maxx, maxy
