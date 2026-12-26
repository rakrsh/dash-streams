"""Open-Meteo weather API client with caching, retries, and deterministic fallback."""

from __future__ import annotations

import json
import math
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"


@dataclass(frozen=True)
class Station:
    key: str
    name: str
    region: str
    lat: float
    lon: float


STATIONS: dict[str, Station] = {
    "pune": Station("pune", "Pune", "Maharashtra", 18.5204, 73.8567),
    "mumbai": Station("mumbai", "Mumbai", "Maharashtra", 19.0760, 72.8777),
    "bengaluru": Station("bengaluru", "Bengaluru", "Karnataka", 12.9716, 77.5946),
    "delhi": Station("delhi", "New Delhi", "Delhi", 28.6139, 77.2090),
    "chennai": Station("chennai", "Chennai", "Tamil Nadu", 13.0827, 80.2707),
    "kolkata": Station("kolkata", "Kolkata", "West Bengal", 22.5726, 88.3639),
    "bhubaneswar": Station("bhubaneswar", "Bhubaneswar", "Odisha", 20.2961, 85.8245),
}

_CACHE: dict[tuple[str, int], tuple[float, dict[str, Any]]] = {}


def _synthetic_weather(station: Station, hours: int = 48) -> dict[str, Any]:
    now_epoch = int(time.time())
    times = [
        time.strftime("%Y-%m-%dT%H:00", time.gmtime(now_epoch + i * 3600)) for i in range(hours)
    ]
    base_temp = {
        "pune": 26.5,
        "mumbai": 29.0,
        "bengaluru": 24.0,
        "delhi": 21.5,
        "chennai": 30.2,
        "kolkata": 27.4,
        "bhubaneswar": 28.1,
    }.get(station.key, 26.0)

    temps = [round(base_temp + 4.5 * math.sin((i - 8) * math.pi / 12), 1) for i in range(hours)]
    humidity = [
        int(max(30, min(95, 72 - 14 * math.sin((i - 8) * math.pi / 12)))) for i in range(hours)
    ]
    wind = [round(8.5 + 3.2 * math.cos(i * math.pi / 9), 1) for i in range(hours)]
    precip = [round(max(0.0, 1.8 * math.sin(i * 0.45) - 1.1), 1) for i in range(hours)]

    return {
        "source": "synthetic-fallback",
        "station": station.__dict__,
        "current": {
            "temperature_2m": temps[0],
            "relative_humidity_2m": humidity[0],
            "wind_speed_10m": wind[0],
            "precipitation": precip[0],
        },
        "hourly": {
            "time": times,
            "temperature_2m": temps,
            "relative_humidity_2m": humidity,
            "wind_speed_10m": wind,
            "precipitation": precip,
        },
    }


def fetch_weather(
    station_key: str, forecast_days: int = 2, ttl_seconds: int = 300
) -> dict[str, Any]:
    station = STATIONS.get(station_key, STATIONS["pune"])
    cache_key = (station.key, forecast_days)
    now = time.time()
    if cache_key in _CACHE and now - _CACHE[cache_key][0] < ttl_seconds:
        return _CACHE[cache_key][1]

    params = urllib.parse.urlencode(
        {
            "latitude": station.lat,
            "longitude": station.lon,
            "current": "temperature_2m,relative_humidity_2m,wind_speed_10m,precipitation",
            "hourly": "temperature_2m,relative_humidity_2m,wind_speed_10m,precipitation",
            "forecast_days": forecast_days,
            "timezone": "auto",
        }
    )
    url = f"{OPEN_METEO_URL}?{params}"

    for attempt in range(2):
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": "dash-weather-telemetry-suite/0.2"}
            )
            with urllib.request.urlopen(req, timeout=6) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            payload["source"] = "open-meteo"
            payload["station"] = station.__dict__
            _CACHE[cache_key] = (now, payload)
            return payload
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
            if attempt == 1:
                fallback = _synthetic_weather(station, hours=forecast_days * 24)
                _CACHE[cache_key] = (now, fallback)
                return fallback
            time.sleep(0.25)

    return _synthetic_weather(station, hours=forecast_days * 24)


def stations_geojson(payload_mode: str = "stations", active_key: str = "pune") -> dict[str, Any]:
    if payload_mode == "empty_fc":
        return {"type": "FeatureCollection", "features": []}
    if payload_mode == "invalid_coords":
        return {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "id": "oob-1",
                    "geometry": {"type": "Point", "coordinates": [999.0, -999.0]},
                    "properties": {"name": "Out-of-Bounds Sensor", "active": False},
                }
            ],
        }
    if payload_mode == "null_geometry":
        return {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "id": "null-1",
                    "geometry": None,
                    "properties": {"name": "Null Geometry Node", "active": False},
                }
            ],
        }

    features = []
    for key, st in STATIONS.items():
        data = fetch_weather(key, forecast_days=1)
        cur = data.get("current", {})
        features.append(
            {
                "type": "Feature",
                "id": key,
                "geometry": {"type": "Point", "coordinates": [st.lon, st.lat]},
                "properties": {
                    "name": st.name,
                    "region": st.region,
                    "active": key == active_key,
                    "temp_c": cur.get("temperature_2m"),
                    "humidity_pct": cur.get("relative_humidity_2m"),
                    "wind_kmh": cur.get("wind_speed_10m"),
                    "source": data.get("source"),
                },
            }
        )
    return {"type": "FeatureCollection", "features": features}
