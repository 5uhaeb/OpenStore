"""Reviewed capability/coverage metadata for built-in bounded provider adapters."""
from dataclasses import dataclass
@dataclass(frozen=True)
class Provider:
    id: str
    capability: str
    coverage: str
    kind: str
    terms: str
    production_review: bool = True

PROVIDERS={
    "usgs":Provider("usgs","earthquake_events","global, M2.5+ trailing day","observed events","USGS terms and attribution"),
    "noaa-clouds":Provider("noaa-clouds","infrared_imagery","global mosaic, polar gaps","observed image","NOAA/NWS data terms and attribution"),
    "noaa-radar":Provider("noaa-radar","radar_reflectivity","CONUS","observed image","NOAA/NWS data terms and attribution"),
    "weather-preview":Provider("weather-preview","point_weather","global model grid","model estimate","Open-Meteo hosted free noncommercial; self-host AGPL"),
    "air-quality-preview":Provider("air-quality-preview","point_air_quality","global model grid","model estimate","Open-Meteo hosted free noncommercial; self-host AGPL"),
    "marine-preview":Provider("marine-preview","ocean_wave_conditions","ocean model grid","model estimate","Open-Meteo hosted free noncommercial; self-host AGPL"),
    "elevation-preview":Provider("elevation-preview","point_elevation","available DEM grid","terrain estimate","Open-Meteo hosted free noncommercial; review underlying DEM terms"),
}
def candidates(capability):
    return [p for p in PROVIDERS.values() if p.capability==capability]
def substitution_status(provider_id, capability, *, equivalent_test=False, license_cleared=False, device_tested=False):
    p=PROVIDERS.get(provider_id)
    if p is None or p.capability!=capability:return "incompatible"
    return "verified" if equivalent_test and license_cleared and device_tested else "candidate"
