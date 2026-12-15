import json

import httpx
from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from app.core.config import settings
from app.core.sparql import SparqlService


router = APIRouter(prefix="/sparql", tags=["SPARQL"])

templates = Jinja2Templates(directory="app/templates")


@router.get("/", response_class=HTMLResponse)
async def sparql_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="sparql.html",
        context={
            "is_htmx": request.headers.get("HX-Request") == "true",
        },
    )


@router.post("/execute", response_class=HTMLResponse)
async def execute_query(
    request: Request,
    query: str = Form(...),
):
    if not query.strip():
        return templates.TemplateResponse(
            request=request,
            name="sparql_result.html",
            context={"error": "Enter a SPARQL query."},
        )

    service = SparqlService(settings.sparql_endpoint)

    try:
        result = await service.query(query)

        return templates.TemplateResponse(
            request=request,
            name="sparql_result.html",
            context={
                "result_json": json.dumps(
                    result,
                    indent=2,
                    ensure_ascii=False,
                ),
                "error": None,
            },
        )

    except httpx.HTTPStatusError as exc:
        error = (
            f"SPARQL endpoint returned HTTP "
            f"{exc.response.status_code}:\n"
            f"{exc.response.text}"
        )

    except httpx.HTTPError as exc:
        error = f"Could not reach SPARQL endpoint: {exc}"

    except ValueError as exc:
        error = str(exc)

    return templates.TemplateResponse(
        request=request,
        name="sparql_result.html",
        context={
            "error": error,
            "result_json": None,
        },
    )
