from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from app.services.equipment import EquipmentService
from app.services.geographical_location import GeographicalLocationService
from app.services.topology import TopologyService


router = APIRouter(prefix="/map", tags=["Map"])
templates = Jinja2Templates(directory="app/templates")


@router.get("/", response_class=HTMLResponse)
async def map_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="map.html",
        context={
            "is_htmx": request.headers.get("HX-Request") == "true",
        },
    )


@router.get("/substations")
async def substations():
    equipment = EquipmentService()
    geographical_location = GeographicalLocationService()

    substations = await equipment.get_substations()

    locations = await geographical_location.get_locations(
        [substation["id"] for substation in substations]
    )

    features = []
    seen = set()

    for location in locations:
        identifier = location["resource"]

        substation = next(
            (
                item for item in substations
                if item["id"] == identifier
            ),
            None,
        )

        if substation is None:
            continue

        longitude = location["longitude"]
        latitude = location["latitude"]

        key = (identifier, longitude, latitude)

        if key in seen:
            continue

        seen.add(key)

        features.append({
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": [longitude, latitude],
            },
            "properties": {
                "id": identifier,
                "name": substation["name"],
                "voltage_kv": substation["voltage_kv"],
            },
        })

    return {
        "type": "FeatureCollection",
        "features": features,
    }


@router.get("/connections")
async def station_connections():
    topology = TopologyService()
    geographical_location = GeographicalLocationService()

    connections = await topology.get_station_connections()

    station_ids = list({
        station_id
        for connection in connections
        for station_id in (
            connection["station1"]["id"],
            connection["station2"]["id"],
        )
    })

    locations = await geographical_location.get_locations(station_ids)

    station_positions = {}

    for location in locations:
        station_positions.setdefault(
            location["resource"],
            [
                location["longitude"],
                location["latitude"],
            ],
        )

    features = []
    seen = set()

    for connection in connections:
        station1 = connection["station1"]
        station2 = connection["station2"]

        id1 = station1["id"]
        id2 = station2["id"]

        if id1 not in station_positions or id2 not in station_positions:
            continue

        key = tuple(sorted((id1, id2)))

        if key in seen:
            continue

        seen.add(key)

        features.append({
            "type": "Feature",
            "geometry": {
                "type": "LineString",
                "coordinates": [
                    station_positions[id1],
                    station_positions[id2],
                ],
            },
            "properties": {
                "station1": station1["name"],
                "station2": station2["name"],
                "station1_id": id1,
                "station2_id": id2,
            },
        })

    return {
        "type": "FeatureCollection",
        "features": features,
    }


@router.get("/usage-points")
async def usage_points():
    equipment_service = EquipmentService()
    location_service = GeographicalLocationService()

    usage_points = await equipment_service.get_usage_points()

    energy_consumer_ids = [
        item["energy_consumer"]
        for item in usage_points
    ]

    locations = await location_service.get_locations(
        energy_consumer_ids
    )

    locations_by_resource = {
        item["resource"]: item
        for item in locations
    }

    features = []

    for item in usage_points:
        location = locations_by_resource.get(
            item["energy_consumer"]
        )

        if not location:
            continue

        features.append({
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": [
                    location["longitude"],
                    location["latitude"],
                ],
            },
            "properties": {
                "id": item["id"],
                "name": item["name"],
                "ean": item["ean"],
                "energy_consumer": item["energy_consumer"],
            },
        })

    return {
        "type": "FeatureCollection",
        "features": features,
    }
