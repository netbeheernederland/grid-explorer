import time

import httpx
from fastapi import APIRouter, Request
from fastapi.templating import Jinja2Templates

from app.core.config import settings
from app.core.usecase_registry import registry
from app.services.sparql import SparqlService

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


@router.get("/health/")
async def health(request: Request):
    oxigraph = {
        "status": "unavailable",
        "response_time_ms": None,
        "data_available": None,
        "error": None,
    }

    service = SparqlService(settings.sparql_endpoint)
    start = time.perf_counter()

    try:
        result = await service.query("ASK { ?s ?p ?o }")

        oxigraph.update({
            "status": "ok",
            "response_time_ms": round(
                (time.perf_counter() - start) * 1000, 2
            ),
            "data_available": result.get("boolean", False),
        })

    except (httpx.HTTPError, ValueError) as exc:
        oxigraph["error"] = str(exc)

    return templates.TemplateResponse(
        request=request,
        name="health.html",
        context={
            "application": settings.app_name,
            "sparql_endpoint": settings.sparql_endpoint,
            "usecase_count": len(registry.usecases),
            "oxigraph": oxigraph,
        },
    )
