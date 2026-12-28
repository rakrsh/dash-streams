"""Deterministic synthetic physics, route, and finance generators."""

from __future__ import annotations

import hashlib
import math
import random


def payload_hash(payload: dict) -> str:
    import json

    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def wing_mesh(
    span_m: float,
    aspect_ratio: float,
    sweep_deg: float,
    taper_ratio: float,
    fold_hinge_eta: float,
    resolution: int = 18,
) -> dict:
    sweep_rad = math.radians(sweep_deg)
    tip_chord = span_m / aspect_ratio / 2
    root_chord = tip_chord / taper_ratio
    x: list[float] = []
    y: list[float] = []
    z: list[float] = []
    intensity: list[float] = []

    for i in range(resolution):
        eta = i / (resolution - 1)
        y_i = -span_m / 2 + span_m * eta
        chord = root_chord + (tip_chord - root_chord) * abs(eta - 0.5) * 2
        sweep_offset = abs(eta - 0.5) * span_m * math.tan(sweep_rad) * 0.35
        fold = 1.0 if eta <= fold_hinge_eta else -0.15
        for j in range(resolution):
            chord_fraction = j / (resolution - 1)
            x_i = (chord_fraction - 0.5) * chord + sweep_offset
            z_i = (0.08 * math.sin(chord_fraction * math.pi) * chord) * fold
            x.append(x_i)
            y.append(y_i)
            z.append(z_i)
            intensity.append(abs(y_i) / (span_m / 2) * 40 + 60)

    i_list: list[int] = []
    j_list: list[int] = []
    k_list: list[int] = []
    for row in range(resolution - 1):
        for col in range(resolution - 1):
            base = row * resolution + col
            i_list.extend([base, base + 1])
            j_list.extend([base + 1, base + resolution])
            k_list.extend([base + resolution, base + resolution + 1])

    return {
        "x": x,
        "y": y,
        "z": z,
        "i": i_list,
        "j": j_list,
        "k": k_list,
        "intensity": intensity,
    }


def wing_results(
    span_m: float,
    aspect_ratio: float,
    sweep_deg: float,
    taper_ratio: float,
    fold_eta: float,
    material: str,
) -> dict:
    folded_span = span_m * (1 - max(0.0, fold_eta - 0.70) * 0.82)
    material_factor = {
        "CFRP Composite": 1.0,
        "Al-Li 2099": 1.12,
        "Hybrid Titanium-CFRP": 1.18,
    }[material]
    wing_mass = 1880 + span_m * 92 + aspect_ratio * 86 + 520 * abs(sweep_deg - 24) / 10
    wing_mass *= material_factor
    wing_mass += max(0.0, fold_eta - 0.84) * 900
    ref_area = span_m**2 / aspect_ratio
    return {
        "folded_span_m": round(folded_span, 1),
        "wing_mass_kg": int(round(wing_mass)),
        "ref_area_m2": round(ref_area, 1),
        "icao_gate_code": "Code C" if folded_span <= 36.0 else "Code E",
    }


def chord_bending_profiles(
    span_m: float,
    aspect_ratio: float,
    taper_ratio: float,
) -> tuple[list[float], list[float], list[float], list[float]]:
    stations = [i / 12 for i in range(13)]
    lateral = [(-span_m / 2 + span_m * eta) for eta in stations]
    tip_chord = span_m / aspect_ratio / 2
    root_chord = tip_chord / taper_ratio
    chords = [
        root_chord + (tip_chord - root_chord) * abs(eta - 0.5) * 2
        for eta in stations
    ]
    moment = [
        max(0.0, (1 - abs(eta - 0.5) * 1.8) ** 2) * span_m * 610
        for eta in stations
    ]
    stress = [value * 0.092 + 84 * taper_ratio for value in moment]
    return lateral, chords, moment, stress


def simulation_results(
    mach: float,
    altitude_ft: int,
    roughness: int,
    gla: str,
    span_m: float,
    aspect_ratio: float,
) -> dict:
    contamination_penalty = roughness / 100 * 0.16
    gla_bonus = {"Disabled": 0.0, "Passive Aeroelastic Hinge": 1.1, "Active Fly-by-Wire": 2.2}[gla]
    clean_ld = 16.2 + aspect_ratio * 0.44 - max(0.0, mach - 0.78) * 20
    operational_ld = clean_ld - contamination_penalty * 9 + gla_bonus
    optimal_mach = min(0.86, max(0.72, 0.79 + (aspect_ratio - 18) * 0.006))
    flutter_margin = 26.0 - max(0.0, span_m - 46) * 0.75 - roughness * 0.015
    if gla == "Active Fly-by-Wire":
        flutter_margin += 4.5
    elif gla == "Passive Aeroelastic Hinge":
        flutter_margin += 2.0
    return {
        "cruise_ld_clean": round(clean_ld, 2),
        "cruise_ld_operational": round(operational_ld, 2),
        "optimal_mach": round(optimal_mach, 3),
        "optimal_altitude_ft": altitude_ft,
        "max_operating_mach_mmo": round(min(0.82, optimal_mach + 0.03), 3),
        "flutter_margin_pct": round(flutter_margin, 1),
        "fuel_flow_lookup_id": f"polar-grid-{int(aspect_ratio * 100)}",
    }


def route_result(
    origin: str,
    destination: str,
    gate_code: str,
    operational_ld: float,
    fuel_flow_id: str,
    waypoint: str | None = None,
    airport_coordinates: dict | None = None,
) -> dict:
    airport_coordinates = airport_coordinates or {}

    def haversine(code_a: str, code_b: str) -> float:
        point_a = airport_coordinates.get(code_a)
        point_b = airport_coordinates.get(code_b)
        if not point_a or not point_b:
            return 6500.0
        lat_a = math.radians(point_a["lat"])
        lat_b = math.radians(point_b["lat"])
        delta_lat = lat_b - lat_a
        delta_lon = math.radians(point_b["lon"] - point_a["lon"])
        hav = (
            math.sin(delta_lat / 2) ** 2
            + math.cos(lat_a) * math.cos(lat_b) * math.sin(delta_lon / 2) ** 2
        )
        return 6371.0 * 2 * math.atan2(math.sqrt(hav), math.sqrt(1 - hav))

    route_codes = [origin]
    if waypoint:
        route_codes.append(waypoint)
    route_codes.append(destination)
    distance = sum(
        haversine(route_codes[index], route_codes[index + 1])
        for index in range(len(route_codes) - 1)
    )
    block_time = distance / 810 + 0.75
    baseline_fuel = distance * 5.15
    efficiency_delta = max(-20.0, (operational_ld - 22.0) * 1.6)
    block_fuel = baseline_fuel * (1 - efficiency_delta / 100)
    co2_saved = max(0.0, baseline_fuel - block_fuel) * 3.16 / 1000
    gate_penalty = 0 if gate_code == "Code C" else 18500
    return {
        "route_code": f"{origin}-{destination}",
        "distance_km": distance,
        "block_fuel_kg": int(round(block_fuel)),
        "baseline_fuel_delta_pct": round(efficiency_delta, 1),
        "block_time_hrs": round(block_time, 2),
        "co2_saved_tonnes_per_flight": round(co2_saved, 1),
        "gate_penalty_usd_per_turn": gate_penalty,
        "annual_cycles_per_aircraft": 620,
        "fuel_flow_lookup_id": fuel_flow_id,
    }


def monte_carlo(
    fleet_size: int,
    capex_premium_m: float,
    wacc_pct: float,
    fuel_low: float,
    fuel_high: float,
    carbon_low: int,
    carbon_high: int,
    route_fuel_delta_pct: float,
    co2_saved_tonnes: float,
    gate_penalty: int,
    custom_cost: float,
    paths: int = 5000,
) -> dict:
    rng = random.Random(90210 + fleet_size)
    npvs: list[float] = []
    annual_fuel_saving = 3.2e6 * fleet_size * abs(route_fuel_delta_pct) / 14.0
    annual_carbon_saving = co2_saved_tonnes * 620 * 620 * 0.08

    for _ in range(paths):
        fuel_mid = rng.uniform(fuel_low, fuel_high)
        carbon_mid = rng.uniform(carbon_low, carbon_high)
        hinge_cost = rng.uniform(0.18, 0.72) * 1e6 * fleet_size
        fuel_factor = 1.0 + (fuel_mid - 2.8) * 0.12
        carbon_factor = 1.0 + (carbon_mid - 120) * 0.002
        npv = annual_fuel_saving * fuel_factor
        npv += annual_carbon_saving * carbon_factor
        npv -= hinge_cost + gate_penalty * 620 + custom_cost
        npv -= capex_premium_m * 1e6 * fleet_size
        npv *= 1.0 + rng.uniform(-0.08, 0.08)
        npvs.append(npv)

    npvs.sort()
    p10 = npvs[int(paths * 0.10)]
    mean = sum(npvs) / paths
    p50 = npvs[int(paths * 0.50)]
    p90 = npvs[int(paths * 0.90)]
    irr = 8.2 + mean / max(1.0, fleet_size * 20e6) * 100
    irr = min(28.0, max(4.0, irr))
    payback = 3.8 + fleet_size / 150 * 2.2 + wacc_pct / 30
    breakeven = 2.18 + capex_premium_m * 0.045 - abs(route_fuel_delta_pct) * 0.012
    return {
        "mean_npv_usd": int(round(mean)),
        "p10_npv_usd": int(round(p10)),
        "p50_npv_usd": int(round(p50)),
        "p90_npv_usd": int(round(p90)),
        "irr_pct": round(irr, 1),
        "payback_years": round(payback, 1),
        "breakeven_jet_fuel_usd_gal": round(breakeven, 2),
        "npv_samples": npvs,
    }
