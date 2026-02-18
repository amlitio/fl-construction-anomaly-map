import httpx
from typing import Optional, Tuple

async def geocode_nominatim(q: str) -> Optional[Tuple[float,float,float]]:
    # Returns (lon, lat, confidence) or None
    # Nominatim usage policies apply; for production, consider a paid geocoder.
    url = "https://nominatim.openstreetmap.org/search"
    params = {"q": q, "format": "json", "limit": 1}
    headers = {"User-Agent": "flmap-mvp/0.1 (contact: you@example.com)"}
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.get(url, params=params, headers=headers)
        r.raise_for_status()
        data = r.json()
        if not data:
            return None
        lat = float(data[0]["lat"])
        lon = float(data[0]["lon"])
        return lon, lat, 0.6
