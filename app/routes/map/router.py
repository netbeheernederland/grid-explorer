from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from app.services.equipment import EquipmentService
from app.services.geographical_location import GeographicalLocationService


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
            },
        })

    return {
        "type": "FeatureCollection",
        "features": features,
    }
