"""WGS84 geodesic distance (Vincenty) and radius eligibility."""

from __future__ import annotations

import math

# WGS84 ellipsoid
_A = 6378137.0
_F = 1 / 298.257223563
_B = (1 - _F) * _A


def geodesic_distance_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Vincenty inverse formula on the WGS84 ellipsoid. Accurate to < 1 mm."""
    if lat1 == lat2 and lon1 == lon2:
        return 0.0
    L = math.radians(lon2 - lon1)
    U1 = math.atan((1 - _F) * math.tan(math.radians(lat1)))
    U2 = math.atan((1 - _F) * math.tan(math.radians(lat2)))
    sinU1, cosU1 = math.sin(U1), math.cos(U1)
    sinU2, cosU2 = math.sin(U2), math.cos(U2)
    lam = L
    for _ in range(200):
        sin_lam, cos_lam = math.sin(lam), math.cos(lam)
        sin_sigma = math.hypot(cosU2 * sin_lam, cosU1 * sinU2 - sinU1 * cosU2 * cos_lam)
        if sin_sigma == 0:
            return 0.0
        cos_sigma = sinU1 * sinU2 + cosU1 * cosU2 * cos_lam
        sigma = math.atan2(sin_sigma, cos_sigma)
        sin_alpha = cosU1 * cosU2 * sin_lam / sin_sigma
        cos2_alpha = 1 - sin_alpha**2
        cos_2sm = cos_sigma - 2 * sinU1 * sinU2 / cos2_alpha if cos2_alpha else 0.0
        C = _F / 16 * cos2_alpha * (4 + _F * (4 - 3 * cos2_alpha))
        lam_prev = lam
        lam = L + (1 - C) * _F * sin_alpha * (
            sigma + C * sin_sigma * (cos_2sm + C * cos_sigma * (-1 + 2 * cos_2sm**2))
        )
        if abs(lam - lam_prev) < 1e-12:
            break
    else:  # pragma: no cover - only near-antipodal points, irrelevant here
        raise ValueError("Vincenty formula failed to converge")
    u2 = cos2_alpha * (_A**2 - _B**2) / _B**2
    A = 1 + u2 / 16384 * (4096 + u2 * (-768 + u2 * (320 - 175 * u2)))
    B = u2 / 1024 * (256 + u2 * (-128 + u2 * (74 - 47 * u2)))
    d_sigma = B * sin_sigma * (
        cos_2sm
        + B / 4 * (cos_sigma * (-1 + 2 * cos_2sm**2)
                   - B / 6 * cos_2sm * (-3 + 4 * sin_sigma**2) * (-3 + 4 * cos_2sm**2))
    )
    return _B * A * (sigma - d_sigma)


def destination_point(lat: float, lon: float, bearing_deg: float, distance_m: float) -> tuple[float, float]:
    """Vincenty direct formula: point at a given geodesic distance and initial bearing."""
    alpha1 = math.radians(bearing_deg)
    sin_a1, cos_a1 = math.sin(alpha1), math.cos(alpha1)
    tanU1 = (1 - _F) * math.tan(math.radians(lat))
    cosU1 = 1 / math.sqrt(1 + tanU1**2)
    sinU1 = tanU1 * cosU1
    sigma1 = math.atan2(tanU1, cos_a1)
    sin_alpha = cosU1 * sin_a1
    cos2_alpha = 1 - sin_alpha**2
    u2 = cos2_alpha * (_A**2 - _B**2) / _B**2
    A = 1 + u2 / 16384 * (4096 + u2 * (-768 + u2 * (320 - 175 * u2)))
    B = u2 / 1024 * (256 + u2 * (-128 + u2 * (74 - 47 * u2)))
    sigma = distance_m / (_B * A)
    for _ in range(200):
        cos_2sm = math.cos(2 * sigma1 + sigma)
        sin_s, cos_s = math.sin(sigma), math.cos(sigma)
        d_sigma = B * sin_s * (
            cos_2sm + B / 4 * (cos_s * (-1 + 2 * cos_2sm**2)
                               - B / 6 * cos_2sm * (-3 + 4 * sin_s**2) * (-3 + 4 * cos_2sm**2))
        )
        sigma_prev = sigma
        sigma = distance_m / (_B * A) + d_sigma
        if abs(sigma - sigma_prev) < 1e-13:
            break
    sin_s, cos_s = math.sin(sigma), math.cos(sigma)
    cos_2sm = math.cos(2 * sigma1 + sigma)
    tmp = sinU1 * sin_s - cosU1 * cos_s * cos_a1
    lat2 = math.atan2(sinU1 * cos_s + cosU1 * sin_s * cos_a1,
                      (1 - _F) * math.hypot(sin_alpha, tmp))
    lam = math.atan2(sin_s * sin_a1, cosU1 * cos_s - sinU1 * sin_s * cos_a1)
    C = _F / 16 * cos2_alpha * (4 + _F * (4 - 3 * cos2_alpha))
    L = lam - (1 - C) * _F * sin_alpha * (
        sigma + C * sin_s * (cos_2sm + C * cos_s * (-1 + 2 * cos_2sm**2))
    )
    return math.degrees(lat2), lon + math.degrees(L)


def within_radius(distance_m: float, radius_m: float) -> bool:
    """A destination exactly on the radius is eligible. Compared at millimetre precision."""
    return round(distance_m, 3) <= round(radius_m, 3)


# A place this close to a catalog island point (Skiathos, Skopelos, Alonissos town) is on that island: it
# has no road route from the mainland. Koukounaries, at the far end of Skiathos, is 8.6 km from the town
# point; the nearest Pelion place (Katigiorgis) is 12.8 km away.
ISLAND_RADIUS_M = 10000.0


def on_island(lat: float, lon: float, islands: list[tuple[float, float]]) -> bool:
    return any(geodesic_distance_m(lat, lon, ilat, ilon) <= ISLAND_RADIUS_M for ilat, ilon in islands)
