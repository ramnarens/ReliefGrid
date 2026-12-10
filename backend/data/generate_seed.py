"""One-time seed generator for Brahmaputra Flood Response (Guwahati, India).
Run to regenerate backend/data/brahmaputra_flood.json; runtime reads the JSON directly.
"""
from __future__ import annotations

import json
import math
from pathlib import Path


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 2)


def make_road_geom(n1: dict, n2: dict, bend: float = 0.0015) -> list[list[float]]:
    mid_lat = (n1["lat"] + n2["lat"]) / 2 + bend
    mid_lng = (n1["lng"] + n2["lng"]) / 2 - bend * 0.7
    return [
        [n1["lat"], n1["lng"]],
        [round(mid_lat, 5), round(mid_lng, 5)],
        [n2["lat"], n2["lng"]],
    ]


def build_seed() -> dict:
    # 40 nodes around Guwahati (26.10-26.22 N, 91.64-91.84 E)
    nodes = [
        # Warehouses & Suppliers
        {"id": "node-wh-central", "name": "Guwahati Central Depot", "lat": 26.1650, "lng": 91.7450, "node_type": "WAREHOUSE", "elevation_m": 56.0},
        {"id": "node-wh-pandu", "name": "Pandu River Port Jetty", "lat": 26.1680, "lng": 91.6780, "node_type": "JETTY", "elevation_m": 51.0},
        {"id": "node-wh-khanapara", "name": "Khanapara East Depot", "lat": 26.1220, "lng": 91.8180, "node_type": "WAREHOUSE", "elevation_m": 62.0},
        {"id": "node-sup-nalbari", "name": "Nalbari Highway Entry", "lat": 26.1850, "lng": 91.6520, "node_type": "SUPPLIER", "elevation_m": 57.0},
        {"id": "node-sup-nagaon", "name": "Nagaon East Highway", "lat": 26.1350, "lng": 91.8450, "node_type": "SUPPLIER", "elevation_m": 60.0},
        {"id": "node-sup-tezpur", "name": "Tezpur North Link", "lat": 26.2150, "lng": 91.7650, "node_type": "SUPPLIER", "elevation_m": 58.0},
        {"id": "node-sup-shillong", "name": "Shillong GS Road Entry", "lat": 26.1020, "lng": 91.8250, "node_type": "SUPPLIER", "elevation_m": 72.0},

        # 6 Camps
        {"id": "node-camp-panbazar", "name": "Panbazar Riverfront Camp", "lat": 26.1865, "lng": 91.7420, "node_type": "CAMP", "elevation_m": 50.5},
        {"id": "node-camp-jalukbari", "name": "Jalukbari University Camp", "lat": 26.1535, "lng": 91.6620, "node_type": "CAMP", "elevation_m": 54.0},
        {"id": "node-camp-majuli", "name": "North Bank Char Camp", "lat": 26.2020, "lng": 91.7050, "node_type": "CAMP", "elevation_m": 49.5},
        {"id": "node-camp-dispur", "name": "Dispur Relief Hub", "lat": 26.1410, "lng": 91.7900, "node_type": "CAMP", "elevation_m": 55.5},
        {"id": "node-camp-noonmati", "name": "Noonmati Industrial Camp", "lat": 26.1780, "lng": 91.8050, "node_type": "CAMP", "elevation_m": 53.0},
        {"id": "node-camp-kamakhya", "name": "Kamakhya Foothill Camp", "lat": 26.1620, "lng": 91.7050, "node_type": "CAMP", "elevation_m": 64.0},

        # Key Intersections & Bridges (27 nodes -> total 40)
        {"id": "node-saraighat-s", "name": "Saraighat Bridge South", "lat": 26.1705, "lng": 91.6680, "node_type": "BRIDGE", "elevation_m": 55.0},
        {"id": "node-saraighat-n", "name": "Saraighat Bridge North", "lat": 26.1920, "lng": 91.6720, "node_type": "BRIDGE", "elevation_m": 55.0},
        {"id": "node-maligaon", "name": "Maligaon Junction", "lat": 26.1610, "lng": 91.6910, "node_type": "INTERSECTION", "elevation_m": 54.5},
        {"id": "node-bharalumukh", "name": "Bharalumukh Crossing", "lat": 26.1735, "lng": 91.7250, "node_type": "INTERSECTION", "elevation_m": 52.0},
        {"id": "node-fancy-bazar", "name": "Fancy Bazar", "lat": 26.1830, "lng": 91.7350, "node_type": "INTERSECTION", "elevation_m": 51.0},
        {"id": "node-paltan-bazar", "name": "Paltan Bazar Hub", "lat": 26.1790, "lng": 91.7510, "node_type": "INTERSECTION", "elevation_m": 54.0},
        {"id": "node-chandmari", "name": "Chandmari Flyover", "lat": 26.1835, "lng": 91.7730, "node_type": "INTERSECTION", "elevation_m": 53.5},
        {"id": "node-bhangagarh", "name": "Bhangagarh GS Road", "lat": 26.1640, "lng": 91.7680, "node_type": "INTERSECTION", "elevation_m": 55.0},
        {"id": "node-ulubari", "name": "Ulubari Crossing", "lat": 26.1715, "lng": 91.7580, "node_type": "INTERSECTION", "elevation_m": 54.5},
        {"id": "node-ganeshguri", "name": "Ganeshguri Flyover", "lat": 26.1505, "lng": 91.7810, "node_type": "INTERSECTION", "elevation_m": 56.0},
        {"id": "node-sixmile", "name": "Six Mile Junction", "lat": 26.1360, "lng": 91.8050, "node_type": "INTERSECTION", "elevation_m": 58.0},
        {"id": "node-beltola", "name": "Beltola Tiniali", "lat": 26.1280, "lng": 91.7920, "node_type": "INTERSECTION", "elevation_m": 57.5},
        {"id": "node-basistha", "name": "Basistha Chariali", "lat": 26.1150, "lng": 91.7850, "node_type": "INTERSECTION", "elevation_m": 59.0},
        {"id": "node-lokhra", "name": "Lokhra NH-27", "lat": 26.1190, "lng": 91.7480, "node_type": "INTERSECTION", "elevation_m": 57.0},
        {"id": "node-lalganesh", "name": "Lalganesh Junction", "lat": 26.1370, "lng": 91.7420, "node_type": "INTERSECTION", "elevation_m": 55.5},
        {"id": "node-kahilipara", "name": "Kahilipara Bypass", "lat": 26.1350, "lng": 91.7620, "node_type": "INTERSECTION", "elevation_m": 56.5},
        {"id": "node-gorchuk", "name": "Gorchuk NH-27", "lat": 26.1260, "lng": 91.7080, "node_type": "INTERSECTION", "elevation_m": 56.0},
        {"id": "node-isbt", "name": "Betkuchi ISBT", "lat": 26.1220, "lng": 91.7250, "node_type": "INTERSECTION", "elevation_m": 56.5},
        {"id": "node-adabari", "name": "Adabari Bus Stand", "lat": 26.1655, "lng": 91.6820, "node_type": "INTERSECTION", "elevation_m": 53.0},
        {"id": "node-fatasil", "name": "Fatasil Ambari", "lat": 26.1560, "lng": 91.7280, "node_type": "INTERSECTION", "elevation_m": 54.0},
        {"id": "node-zoo-road", "name": "RG Baruah Zoo Road", "lat": 26.1710, "lng": 91.7820, "node_type": "BRIDGE", "elevation_m": 53.5},
        {"id": "node-naregni", "name": "Narengi Tinali", "lat": 26.1680, "lng": 91.8250, "node_type": "INTERSECTION", "elevation_m": 56.5},
        {"id": "node-vip-road", "name": "VIP Road Borbari", "lat": 26.1480, "lng": 91.8150, "node_type": "INTERSECTION", "elevation_m": 57.0},
        {"id": "node-hatigaon", "name": "Hatigaon Chariali", "lat": 26.1390, "lng": 91.7750, "node_type": "INTERSECTION", "elevation_m": 56.0},
        {"id": "node-northbank-w", "name": "Amingaon West", "lat": 26.1980, "lng": 91.6850, "node_type": "INTERSECTION", "elevation_m": 52.0},
        {"id": "node-northbank-e", "name": "North Guwahati Ferry", "lat": 26.1960, "lng": 91.7280, "node_type": "JETTY", "elevation_m": 50.5},
        {"id": "node-dharapur", "name": "Dharapur NH-17", "lat": 26.1410, "lng": 91.6480, "node_type": "INTERSECTION", "elevation_m": 55.0},
    ]
    node_map = {n["id"]: n for n in nodes}

    # ~70 edges (undirected pairs -> we store bidirectional edges or handle undirected in routing;
    # let's store 70 directional/undirected edges with explicit id so routing treats each edge as bidirectional!)
    raw_edges = [
        ("edge-jaluk-saraighat", "Jalukbari - Saraighat", "node-camp-jalukbari", "node-saraighat-s", "ROAD", 45, 0.0, "OPEN"),
        ("edge-jaluk-dharapur", "Jalukbari - Dharapur", "node-camp-jalukbari", "node-dharapur", "ROAD", 50, 0.0, "OPEN"),
        ("edge-dharapur-gorchuk", "Dharapur - Gorchuk NH27", "node-dharapur", "node-gorchuk", "ROAD", 60, 0.0, "OPEN"),
        ("edge-gorchuk-isbt", "Gorchuk - ISBT NH27", "node-gorchuk", "node-isbt", "ROAD", 60, 0.0, "OPEN"),
        ("edge-isbt-lokhra", "ISBT - Lokhra NH27", "node-isbt", "node-lokhra", "ROAD", 60, 0.0, "OPEN"),
        ("edge-lokhra-basistha", "Lokhra - Basistha NH27", "node-lokhra", "node-basistha", "ROAD", 60, 0.0, "OPEN"),
        ("edge-basistha-khanapara", "Basistha - Khanapara NH27", "node-basistha", "node-wh-khanapara", "ROAD", 55, 0.0, "OPEN"),
        ("edge-khanapara-shillong", "Khanapara - Shillong Hwy", "node-wh-khanapara", "node-sup-shillong", "ROAD", 50, 0.0, "OPEN"),
        ("edge-khanapara-sixmile", "Khanapara - Six Mile", "node-wh-khanapara", "node-sixmile", "ROAD", 45, 0.0, "OPEN"),
        ("edge-sixmile-nagaon", "Six Mile - Nagaon Hwy", "node-sixmile", "node-sup-nagaon", "ROAD", 55, 0.0, "OPEN"),
        ("edge-sixmile-dispur", "Six Mile - Dispur", "node-sixmile", "node-camp-dispur", "ROAD", 40, 0.0, "OPEN"),
        ("edge-sixmile-vip", "Six Mile - VIP Road", "node-sixmile", "node-vip-road", "ROAD", 45, 0.0, "OPEN"),
        ("edge-vip-naregni", "VIP Road - Narengi", "node-vip-road", "node-naregni", "ROAD", 45, 0.0, "OPEN"),
        ("edge-naregni-noonmati", "Narengi - Noonmati", "node-naregni", "node-camp-noonmati", "ROAD", 40, 0.0, "OPEN"),
        ("edge-naregni-nagaon", "Narengi - Nagaon Link", "node-naregni", "node-sup-nagaon", "ROAD", 45, 0.0, "OPEN"),
        ("edge-beltola-basistha", "Beltola - Basistha", "node-beltola", "node-basistha", "ROAD", 40, 0.0, "OPEN"),
        ("edge-beltola-sixmile", "Beltola - Six Mile", "node-beltola", "node-sixmile", "ROAD", 40, 0.0, "OPEN"),
        ("edge-beltola-dispur", "Beltola - Dispur", "node-beltola", "node-camp-dispur", "ROAD", 35, 0.0, "OPEN"),
        ("edge-hatigaon-beltola", "Hatigaon - Beltola", "node-hatigaon", "node-beltola", "ROAD", 35, 0.0, "OPEN"),
        ("edge-hatigaon-ganeshguri", "Hatigaon - Ganeshguri", "node-hatigaon", "node-ganeshguri", "ROAD", 35, 0.0, "OPEN"),
        ("edge-hatigaon-kahilipara", "Hatigaon - Kahilipara", "node-hatigaon", "node-kahilipara", "ROAD", 35, 0.0, "OPEN"),
        ("edge-kahilipara-lalganesh", "Kahilipara - Lalganesh", "node-kahilipara", "node-lalganesh", "ROAD", 40, 0.0, "OPEN"),
        ("edge-lalganesh-lokhra", "Lalganesh - Lokhra", "node-lalganesh", "node-lokhra", "ROAD", 40, 0.0, "OPEN"),
        ("edge-lalganesh-fatasil", "Lalganesh - Fatasil", "node-lalganesh", "node-fatasil", "ROAD", 35, 0.0, "OPEN"),
        ("edge-fatasil-bharalumukh", "Fatasil - Bharalumukh", "node-fatasil", "node-bharalumukh", "ROAD", 35, 0.0, "OPEN"),
        ("edge-fatasil-central", "Fatasil - Central Depot", "node-fatasil", "node-wh-central", "ROAD", 40, 0.0, "OPEN"),
        ("edge-maligaon-jalukbari", "Maligaon - Jalukbari", "node-maligaon", "node-camp-jalukbari", "ROAD", 40, 0.0, "OPEN"),
        ("edge-maligaon-kamakhya", "Maligaon - Kamakhya", "node-maligaon", "node-camp-kamakhya", "ROAD", 35, 0.0, "OPEN"),
        ("edge-maligaon-adabari", "Maligaon - Adabari", "node-maligaon", "node-adabari", "ROAD", 40, 0.0, "OPEN"),
        ("edge-adabari-pandu", "Adabari - Pandu Jetty", "node-adabari", "node-wh-pandu", "ROAD", 35, 0.0, "OPEN"),
        ("edge-adabari-saraighat", "Adabari - Saraighat", "node-adabari", "node-saraighat-s", "ROAD", 40, 0.0, "OPEN"),
        ("edge-kamakhya-bharalumukh", "Kamakhya - Bharalumukh", "node-camp-kamakhya", "node-bharalumukh", "ROAD", 35, 0.0, "OPEN"),
        ("edge-bharalumukh-fancy", "Bharalumukh - Fancy Bazar", "node-bharalumukh", "node-fancy-bazar", "ROAD", 30, 0.1, "OPEN"),
        ("edge-fancy-panbazar", "Fancy Bazar - Panbazar Camp", "node-fancy-bazar", "node-camp-panbazar", "ROAD", 30, 0.25, "RISKY"),
        ("edge-panbazar-paltan", "Panbazar - Paltan Bazar", "node-camp-panbazar", "node-paltan-bazar", "ROAD", 30, 0.15, "OPEN"),
        ("edge-paltan-central", "Paltan Bazar - Central Depot", "node-paltan-bazar", "node-wh-central", "ROAD", 35, 0.0, "OPEN"),
        ("edge-paltan-ulubari", "Paltan Bazar - Ulubari", "node-paltan-bazar", "node-ulubari", "ROAD", 35, 0.0, "OPEN"),
        ("edge-ulubari-central", "Ulubari - Central Depot", "node-ulubari", "node-wh-central", "ROAD", 40, 0.0, "OPEN"),
        ("edge-ulubari-bhangagarh", "Ulubari - Bhangagarh GS", "node-ulubari", "node-bhangagarh", "ROAD", 40, 0.0, "OPEN"),
        ("edge-bhangagarh-ganeshguri", "Bhangagarh - Ganeshguri GS", "node-bhangagarh", "node-ganeshguri", "ROAD", 40, 0.0, "OPEN"),
        ("edge-ganeshguri-dispur", "Ganeshguri - Dispur", "node-ganeshguri", "node-camp-dispur", "ROAD", 40, 0.0, "OPEN"),
        ("edge-bhangagarh-zooroad", "Bhangagarh - Zoo Road Bridge", "node-bhangagarh", "node-zoo-road", "ROAD", 35, 0.0, "OPEN"),
        ("edge-zooroad-chandmari", "Zoo Road Bridge - Chandmari", "node-zoo-road", "node-chandmari", "ROAD", 35, 0.0, "OPEN"),
        ("edge-chandmari-paltan", "Chandmari - Paltan Bazar", "node-chandmari", "node-paltan-bazar", "ROAD", 35, 0.0, "OPEN"),
        ("edge-chandmari-noonmati", "Chandmari - Noonmati Direct", "node-chandmari", "node-camp-noonmati", "ROAD", 40, 0.15, "OPEN"),
        ("edge-zooroad-noonmati", "Zoo Road - Noonmati", "node-zoo-road", "node-camp-noonmati", "ROAD", 38, 0.0, "OPEN"),
        ("edge-zooroad-vip", "Zoo Road - VIP Road", "node-zoo-road", "node-vip-road", "ROAD", 40, 0.0, "OPEN"),
        ("edge-dispur-vip", "Dispur - VIP Road", "node-camp-dispur", "node-vip-road", "ROAD", 40, 0.0, "OPEN"),
        ("edge-central-bharalumukh", "Central Depot - Bharalumukh", "node-wh-central", "node-bharalumukh", "ROAD", 35, 0.0, "OPEN"),
        ("edge-central-fatasil-2", "Central Depot - Lalganesh", "node-wh-central", "node-lalganesh", "ROAD", 40, 0.0, "OPEN"),
        ("edge-saraighat-bridge", "Saraighat River Bridge", "node-saraighat-s", "node-saraighat-n", "ROAD", 45, 0.0, "OPEN"),
        ("edge-saraighatn-nalbari", "Saraighat N - Nalbari Hwy", "node-saraighat-n", "node-sup-nalbari", "ROAD", 50, 0.0, "OPEN"),
        ("edge-saraighatn-amingaon", "Saraighat N - Amingaon", "node-saraighat-n", "node-northbank-w", "ROAD", 40, 0.0, "OPEN"),
        ("edge-amingaon-majuli", "North Bank Causeway (Low)", "node-northbank-w", "node-camp-majuli", "ROAD", 35, 0.25, "RISKY"),
        ("edge-majuli-northferry", "Char Camp - North Ferry", "node-camp-majuli", "node-northbank-e", "ROAD", 30, 0.2, "RISKY"),
        ("edge-northferry-tezpur", "North Ferry - Tezpur Link", "node-northbank-e", "node-sup-tezpur", "ROAD", 50, 0.0, "OPEN"),
        ("edge-nalbari-jaluk", "Nalbari - Jalukbari", "node-sup-nalbari", "node-saraighat-n", "ROAD", 50, 0.0, "OPEN"),
        ("edge-gorchuk-maligaon", "Gorchuk - Maligaon Link", "node-gorchuk", "node-maligaon", "ROAD", 40, 0.0, "OPEN"),
        ("edge-isbt-fatasil", "ISBT - Fatasil", "node-isbt", "node-fatasil", "ROAD", 40, 0.0, "OPEN"),
        ("edge-kahilipara-ganeshguri", "Kahilipara - Ganeshguri", "node-kahilipara", "node-ganeshguri", "ROAD", 35, 0.0, "OPEN"),
        ("edge-ulubari-chandmari", "Ulubari - Chandmari", "node-ulubari", "node-chandmari", "ROAD", 35, 0.0, "OPEN"),
        ("edge-panbazar-chandmari", "Panbazar - Chandmari River Rd", "node-camp-panbazar", "node-chandmari", "ROAD", 35, 0.2, "RISKY"),
        ("edge-kamakhya-fatasil", "Kamakhya - Fatasil", "node-camp-kamakhya", "node-fatasil", "ROAD", 35, 0.0, "OPEN"),
        ("edge-dispur-naregni", "Dispur - Narengi Bypass", "node-camp-dispur", "node-naregni", "ROAD", 42, 0.0, "OPEN"),
        ("edge-khanapara-beltola", "Khanapara - Beltola", "node-wh-khanapara", "node-beltola", "ROAD", 45, 0.0, "OPEN"),

        # Water / Boat links on the Brahmaputra
        ("edge-water-pandu-majuli", "Brahmaputra Boat Channel (Pandu-Char)", "node-wh-pandu", "node-camp-majuli", "WATER", 18, 3.5, "OPEN"),
        ("edge-water-pandu-northferry", "Brahmaputra Ferry Channel", "node-wh-pandu", "node-northbank-e", "WATER", 18, 3.5, "OPEN"),
        ("edge-water-northferry-majuli", "North Channel Boat Link", "node-northbank-e", "node-camp-majuli", "WATER", 16, 3.0, "OPEN"),
        ("edge-water-pandu-panbazar", "Riverfront Boat Channel", "node-wh-pandu", "node-camp-panbazar", "WATER", 16, 3.2, "OPEN"),
    ]

    edges = []
    for idx, (eid, name, u, v, mode, speed, depth, status) in enumerate(raw_edges):
        n1, n2 = node_map[u], node_map[v]
        dist = max(0.8, haversine_km(n1["lat"], n1["lng"], n2["lat"], n2["lng"]))
        bend = 0.0012 if idx % 2 == 0 else -0.0012
        edges.append({
            "id": eid,
            "name": name,
            "from_node_id": u,
            "to_node_id": v,
            "geometry": make_road_geom(n1, n2, bend),
            "distance_km": dist,
            "speed_kmh": speed,
            "mode": mode,
            "water_depth_m": depth,
            "status": status,
            "source": "SIMULATED",
            "reason": "Rising riverfront water" if status == "RISKY" else "",
            "confidence": 0.95,
        })

    resources = [
        {"id": "water_litre", "name": "Drinking Water", "unit": "L", "kg_per_unit": 1.0, "m3_per_unit": 0.001, "life_critical": True, "planning_rate": 3.0, "planning_basis": "per_person"},
        {"id": "food_packet", "name": "Food Packets", "unit": "pkts", "kg_per_unit": 0.6, "m3_per_unit": 0.0015, "life_critical": True, "planning_rate": 2.0, "planning_basis": "per_person"},
        {"id": "medical_kit", "name": "Medical Kits", "unit": "kits", "kg_per_unit": 4.0, "m3_per_unit": 0.02, "life_critical": True, "planning_rate": 1.0, "planning_basis": "per_100_people"},
        {"id": "medicine_pack", "name": "Essential Medicine Packs", "unit": "packs", "kg_per_unit": 0.5, "m3_per_unit": 0.002, "life_critical": True, "planning_rate": 1.0, "planning_basis": "per_20_people"},
        {"id": "blanket", "name": "Blankets", "unit": "pcs", "kg_per_unit": 1.2, "m3_per_unit": 0.008, "life_critical": False, "planning_rate": 1.0, "planning_basis": "per_person"},
        {"id": "rescue_kit", "name": "Rescue Kits", "unit": "kits", "kg_per_unit": 12.0, "m3_per_unit": 0.06, "life_critical": True, "planning_rate": 2.0, "planning_basis": "per_severity"},
    ]

    camps = [
        {
            "id": "camp-panbazar", "name": "Panbazar Riverfront Camp", "node_id": "node-camp-panbazar",
            "lat": 26.1865, "lng": 91.7420, "population": 1800, "medical_cases": 45,
            "vulnerable_count": 680, "severity": 4,
            "on_hand": {"water_litre": 600, "food_packet": 400, "medical_kit": 2, "medicine_pack": 15, "blanket": 300, "rescue_kit": 2},
        },
        {
            "id": "camp-jalukbari", "name": "Jalukbari University Camp", "node_id": "node-camp-jalukbari",
            "lat": 26.1535, "lng": 91.6620, "population": 2400, "medical_cases": 8,
            "vulnerable_count": 280, "severity": 2,
            "on_hand": {"water_litre": 4800, "food_packet": 3200, "medical_kit": 14, "medicine_pack": 75, "blanket": 1800, "rescue_kit": 3},
        },
        {
            "id": "camp-majuli", "name": "North Bank Char Camp", "node_id": "node-camp-majuli",
            "lat": 26.2020, "lng": 91.7050, "population": 650, "medical_cases": 20,
            "vulnerable_count": 240, "severity": 4,
            "on_hand": {"water_litre": 250, "food_packet": 150, "medical_kit": 1, "medicine_pack": 5, "blanket": 100, "rescue_kit": 1},
        },
        {
            "id": "camp-dispur", "name": "Dispur Relief Hub", "node_id": "node-camp-dispur",
            "lat": 26.1410, "lng": 91.7900, "population": 1400, "medical_cases": 22,
            "vulnerable_count": 420, "severity": 3,
            "on_hand": {"water_litre": 500, "food_packet": 300, "medical_kit": 2, "medicine_pack": 12, "blanket": 200, "rescue_kit": 1},
        },
        {
            "id": "camp-noonmati", "name": "Noonmati Industrial Camp", "node_id": "node-camp-noonmati",
            "lat": 26.1780, "lng": 91.8050, "population": 1150, "medical_cases": 16,
            "vulnerable_count": 320, "severity": 3,
            "on_hand": {"water_litre": 400, "food_packet": 250, "medical_kit": 2, "medicine_pack": 10, "blanket": 250, "rescue_kit": 1},
        },
        {
            "id": "camp-kamakhya", "name": "Kamakhya Foothill Camp", "node_id": "node-camp-kamakhya",
            "lat": 26.1620, "lng": 91.7050, "population": 600, "medical_cases": 6,
            "vulnerable_count": 140, "severity": 2,
            "on_hand": {"water_litre": 900, "food_packet": 600, "medical_kit": 4, "medicine_pack": 18, "blanket": 400, "rescue_kit": 2},
        },
    ]

    warehouses = [
        {
            "id": "wh-guwahati-central", "name": "Guwahati Central Depot", "node_id": "node-wh-central",
            "lat": 26.1650, "lng": 91.7450, "capacity_m3": 500.0, "has_jetty": False,
            "inventory": {
                "water_litre": {"on_hand": 10000, "reorder_level": 2500},
                "food_packet": {"on_hand": 6500, "reorder_level": 1500},
                "medical_kit": {"on_hand": 12, "reorder_level": 20},
                "medicine_pack": {"on_hand": 180, "reorder_level": 40},
                "blanket": {"on_hand": 2400, "reorder_level": 500},
                "rescue_kit": {"on_hand": 16, "reorder_level": 5},
            },
        },
        {
            "id": "wh-pandu-jetty", "name": "Pandu River Port Warehouse", "node_id": "node-wh-pandu",
            "lat": 26.1680, "lng": 91.6780, "capacity_m3": 350.0, "has_jetty": True,
            "inventory": {
                "water_litre": {"on_hand": 5000, "reorder_level": 1200},
                "food_packet": {"on_hand": 3500, "reorder_level": 800},
                "medical_kit": {"on_hand": 8, "reorder_level": 12},
                "medicine_pack": {"on_hand": 90, "reorder_level": 25},
                "blanket": {"on_hand": 1200, "reorder_level": 300},
                "rescue_kit": {"on_hand": 12, "reorder_level": 4},
            },
        },
        {
            "id": "wh-khanapara", "name": "Khanapara East Depot", "node_id": "node-wh-khanapara",
            "lat": 26.1220, "lng": 91.8180, "capacity_m3": 400.0, "has_jetty": False,
            "inventory": {
                "water_litre": {"on_hand": 4000, "reorder_level": 1200},
                "food_packet": {"on_hand": 3000, "reorder_level": 800},
                "medical_kit": {"on_hand": 6, "reorder_level": 15},
                "medicine_pack": {"on_hand": 80, "reorder_level": 25},
                "blanket": {"on_hand": 1500, "reorder_level": 300},
                "rescue_kit": {"on_hand": 8, "reorder_level": 4},
            },
        },
    ]

    suppliers = [
        {
            "id": "sup-nalbari", "name": "Nalbari Medical & Relief Corp", "node_id": "node-sup-nalbari",
            "lat": 26.1850, "lng": 91.6520, "lead_time_min": 24.0, "reliability": 0.94,
            "stock": {"medical_kit": 80, "medicine_pack": 400, "water_litre": 15000, "food_packet": 8000, "blanket": 2000, "rescue_kit": 30},
        },
        {
            "id": "sup-nagaon", "name": "Nagaon Agro & Food Supply", "node_id": "node-sup-nagaon",
            "lat": 26.1350, "lng": 91.8450, "lead_time_min": 28.0, "reliability": 0.91,
            "stock": {"water_litre": 25000, "food_packet": 20000, "blanket": 3000, "medical_kit": 20, "medicine_pack": 100, "rescue_kit": 15},
        },
        {
            "id": "sup-tezpur", "name": "Tezpur Emergency Logistics", "node_id": "node-sup-tezpur",
            "lat": 26.2150, "lng": 91.7650, "lead_time_min": 35.0, "reliability": 0.85,
            "stock": {"rescue_kit": 40, "blanket": 2500, "water_litre": 10000, "food_packet": 6000, "medical_kit": 30, "medicine_pack": 150},
        },
        {
            "id": "sup-shillong", "name": "Shillong Highland Pharma", "node_id": "node-sup-shillong",
            "lat": 26.1020, "lng": 91.8250, "lead_time_min": 30.0, "reliability": 0.96,
            "stock": {"medical_kit": 100, "medicine_pack": 500, "water_litre": 8000, "food_packet": 4000, "blanket": 1000, "rescue_kit": 20},
        },
    ]

    vehicles = [
        {"id": "veh-truck10-1", "name": "Assam Heavy 10T-A", "vehicle_type": "10T Truck", "capacity_kg": 10000.0, "capacity_m3": 40.0, "max_wading_depth_m": 0.6, "mode": "ROAD", "home_node_id": "node-wh-central"},
        {"id": "veh-truck10-2", "name": "Assam Heavy 10T-B", "vehicle_type": "10T Truck", "capacity_kg": 10000.0, "capacity_m3": 40.0, "max_wading_depth_m": 0.6, "mode": "ROAD", "home_node_id": "node-wh-khanapara"},
        {"id": "veh-truck5-1", "name": "Relief Cargo 5T-A", "vehicle_type": "5T Truck", "capacity_kg": 5000.0, "capacity_m3": 22.0, "max_wading_depth_m": 0.5, "mode": "ROAD", "home_node_id": "node-wh-central"},
        {"id": "veh-truck5-2", "name": "Relief Cargo 5T-B", "vehicle_type": "5T Truck", "capacity_kg": 5000.0, "capacity_m3": 22.0, "max_wading_depth_m": 0.5, "mode": "ROAD", "home_node_id": "node-wh-pandu"},
        {"id": "veh-4x4-1", "name": "All-Terrain 4x4-A", "vehicle_type": "4x4 Light Truck", "capacity_kg": 2200.0, "capacity_m3": 10.0, "max_wading_depth_m": 0.85, "mode": "ROAD", "home_node_id": "node-wh-central"},
        {"id": "veh-4x4-2", "name": "All-Terrain 4x4-B", "vehicle_type": "4x4 Light Truck", "capacity_kg": 2200.0, "capacity_m3": 10.0, "max_wading_depth_m": 0.85, "mode": "ROAD", "home_node_id": "node-wh-khanapara"},
        {"id": "veh-van-1", "name": "Rapid Medical Van-A", "vehicle_type": "Relief Van", "capacity_kg": 1200.0, "capacity_m3": 6.0, "max_wading_depth_m": 0.3, "mode": "ROAD", "home_node_id": "node-wh-central"},
        {"id": "veh-van-2", "name": "Rapid Medical Van-B", "vehicle_type": "Relief Van", "capacity_kg": 1200.0, "capacity_m3": 6.0, "max_wading_depth_m": 0.3, "mode": "ROAD", "home_node_id": "node-wh-khanapara"},
        {"id": "veh-boat-1", "name": "Brahmaputra Rescue Boat-1", "vehicle_type": "Rescue Boat", "capacity_kg": 2000.0, "capacity_m3": 12.0, "max_wading_depth_m": 10.0, "mode": "WATER", "home_node_id": "node-wh-pandu"},
        {"id": "veh-boat-2", "name": "Brahmaputra Rescue Boat-2", "vehicle_type": "Rescue Boat", "capacity_kg": 2000.0, "capacity_m3": 12.0, "max_wading_depth_m": 10.0, "mode": "WATER", "home_node_id": "node-wh-pandu"},
    ]
    for v in vehicles:
        n = node_map[v["home_node_id"]]
        v["lat"] = n["lat"]
        v["lng"] = n["lng"]

    flood_zones = [
        {
            "id": "fz-north-char",
            "name": "North Bank Char Inundation",
            "severity": 4,
            "stage": 1,
            "active": True,
            "coordinates": [[[26.193, 91.680], [26.212, 91.685], [26.214, 91.732], [26.192, 91.730], [26.193, 91.680]]],
        },
        {
            "id": "fz-bharalu-basin",
            "name": "Bharalu & Noonmati Floodplain",
            "severity": 3,
            "stage": 2,
            "active": False,
            "coordinates": [[[26.174, 91.768], [26.188, 91.772], [26.187, 91.812], [26.173, 91.808], [26.174, 91.768]]],
        },
        {
            "id": "fz-panbazar-bank",
            "name": "Panbazar Riverfront Surge",
            "severity": 3,
            "stage": 2,
            "active": False,
            "coordinates": [[[26.181, 91.730], [26.191, 91.732], [26.191, 91.752], [26.181, 91.750], [26.181, 91.730]]],
        },
        {
            "id": "fz-gs-road-flash",
            "name": "Bhangagarh-Zoo Road Flash Flood",
            "severity": 2,
            "stage": 3,
            "active": False,
            "coordinates": [[[26.162, 91.762], [26.174, 91.766], [26.174, 91.788], [26.162, 91.785], [26.162, 91.762]]],
        },
    ]

    timeline = [
        {
            "id": "evt-rain-intensify",
            "at_min": 4.0,
            "type": "WEATHER_UPDATE",
            "title": "Monsoon Squall Intensifies",
            "rainfall_mm_hr": 58.0,
            "wind_kmh": 48.0,
            "river_level_m": 51.4,
            "forecast_summary": "Heavy downpour over Guwahati basin; river rising above danger mark (49.68m).",
        },
        {
            "id": "evt-flood-stage-2",
            "at_min": 8.0,
            "type": "FLOOD_EXPAND",
            "title": "Stage 2 Flood Surge — Roads Submerged",
            "activate_zones": ["fz-bharalu-basin", "fz-panbazar-bank"],
            "road_updates": [
                {"edge_id": "edge-chandmari-noonmati", "status": "BLOCKED", "water_depth_m": 1.35, "reason": "Bharalu overflow submerges Chandmari-Noonmati direct road"},
                {"edge_id": "edge-amingaon-majuli", "status": "BLOCKED", "water_depth_m": 1.60, "reason": "North Bank causeway washed out"},
                {"edge_id": "edge-majuli-northferry", "status": "BLOCKED", "water_depth_m": 1.40, "reason": "Char island approach road submerged"},
                {"edge_id": "edge-panbazar-chandmari", "status": "BLOCKED", "water_depth_m": 1.15, "reason": "Riverfront road inundated"},
                {"edge_id": "edge-fancy-panbazar", "status": "RISKY", "water_depth_m": 0.45, "reason": "Standing water 0.45m; 4x4/5T only"},
            ],
            "trigger_replan": True,
        },
        {
            "id": "evt-midroute-failure",
            "at_min": 22.0,
            "type": "ROAD_FAILURE",
            "title": "VIP Road-Narengi Culvert Collapse",
            "activate_zones": ["fz-gs-road-flash"],
            "road_updates": [
                {"edge_id": "edge-vip-naregni", "status": "BLOCKED", "water_depth_m": 1.80, "reason": "Flash flood culvert washout mid-route on VIP Road"},
                {"edge_id": "edge-bhangagarh-zooroad", "status": "BLOCKED", "water_depth_m": 1.50, "reason": "Zoo Road bridge submerged"},
            ],
            "trigger_replan": True,
        },
        {
            "id": "evt-supplier-arrival",
            "at_min": 36.0,
            "type": "SUPPLIER_ARRIVAL",
            "title": "Regional Replenishment Convoy Arrives",
            "trigger_replan": True,
        },
    ]

    return {
        "scenario": {
            "id": "brahmaputra-2026",
            "name": "Brahmaputra Flood Response",
            "region": "Guwahati, Assam, India",
            "description": "Monsoon surge across the Brahmaputra basin impacting 6 relief camps (~8,000 residents).",
            "center_lat": 26.158,
            "center_lng": 91.742,
            "timeline": timeline,
        },
        "initial_weather": {
            "rainfall_mm_hr": 24.0,
            "wind_kmh": 26.0,
            "river_level_m": 49.8,
            "forecast_summary": "Moderate monsoon rain; Brahmaputra river near danger mark.",
            "risk_level": "MODERATE",
        },
        "nodes": nodes,
        "edges": edges,
        "resources": resources,
        "camps": camps,
        "warehouses": warehouses,
        "suppliers": suppliers,
        "vehicles": vehicles,
        "flood_zones": flood_zones,
    }


if __name__ == "__main__":
    out_path = Path(__file__).parent / "brahmaputra_flood.json"
    data = build_seed()
    out_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"Wrote {out_path} ({len(data['nodes'])} nodes, {len(data['edges'])} edges, {len(data['camps'])} camps)")
