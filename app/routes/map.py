from fastapi import APIRouter, Request
from fastapi.templating import Jinja2Templates

from app.services.map import get_substations

router = APIRouter(prefix="/map", tags=["Map"])

templates = Jinja2Templates(directory="app/templates")


@router.get("/")
async def map_page(request: Request):

    is_htmx = request.headers.get("HX-Request") == "true"

    return templates.TemplateResponse(
        request=request,
        name="map.html",
        context={
            "is_htmx": is_htmx,
        },
    )


@router.get("/substations")
async def substations():
    return await get_substations()
