"""Google Maps links (Maps URLs API: no key, opens the app on phones or the website on desktop).

Links use coordinates rather than names, because catalog names may not match Google's.
Building a link sends nothing: the guest's device contacts Google only if they open it.
"""

from __future__ import annotations

from urllib.parse import quote_plus, urlencode

BASE = "https://www.google.com/maps"


def _point(lat: float, lon: float) -> str:
    return f"{lat:.6f},{lon:.6f}"


def directions_url(origin: tuple[float, float], dest: tuple[float, float], mode: str | None = None,
                   via: tuple[float, float] | None = None) -> str:
    params = {"api": "1", "origin": _point(*origin), "destination": _point(*dest)}
    if via is not None:
        params["waypoints"] = _point(*via)
    travelmode = {"driving": "driving", "motorbike": "driving", "walking": "walking", "bicycle": "bicycling"}.get(mode or "")
    if travelmode:
        params["travelmode"] = travelmode
    return f"{BASE}/dir/?{urlencode(params, safe=',')}"



def photos_url(name: str, area: str = "Pelion Greece") -> str:
    """A Google Images search for the place: photos for every beach, village or taverna."""
    return f"https://www.google.com/search?tbm=isch&q={quote_plus(f'{name} {area}')}"
