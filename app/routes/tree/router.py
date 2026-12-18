from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.templating import Jinja2Templates

from app.services.tree import TreeService, DEFAULT_MAX_CHILDREN
from app.core.tree_patterns import get_tree_patterns


router = APIRouter(
    prefix="/tree",
    tags=["Tree Explorer"],
)

templates = Jinja2Templates(directory="app/templates")
service = TreeService()


@router.get("/")
async def tree_page(request: Request):
    template_name = (
        "tree_content.html"
        if request.headers.get("HX-Request") == "true"
        else "tree.html"
    )

    return templates.TemplateResponse(
        request=request,
        name=template_name,
        context={},
    )


@router.get("/patterns")
async def get_patterns():
    return [
        {
            "id": pattern_id,
            "label": definition["label"],
            "description": definition["description"],
        }
        for pattern_id, definition in get_tree_patterns().items()
    ]


@router.get("/node")
async def get_node(resource_id: str = Query(...)):
    try:
        return await service.get_node_details(resource_id)
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=str(exc),
        ) from exc


@router.get("/children")
async def get_children(
    resource_id: str = Query(...),
    mode: str = Query("free", pattern="^(free|pattern)$"),
    pattern: str | None = Query(None),
    level: int = Query(0, ge=0),
    visited: list[str] | None = Query(None),
    hide_connectivity: bool = Query(True),
    max_children: int = Query(
        DEFAULT_MAX_CHILDREN,
        ge=1,
        le=100,
    ),
):
    try:
        if mode == "pattern":
            if not pattern:
                raise HTTPException(
                    status_code=400,
                    detail="A pattern is required in pattern mode",
                )

            definition = get_tree_patterns().get(pattern)

            if definition is None:
                raise HTTPException(
                    status_code=400,
                    detail=f"Unknown tree pattern: {pattern}",
                )

            return await service.get_children(
                resource_id=resource_id,
                mode=mode,
                pattern=definition["levels"],
                level=level,
                visited=visited,
                hide_connectivity=hide_connectivity,
                max_children=max_children,
            )

        return await service.get_children(
            resource_id=resource_id,
            mode=mode,
            visited=visited,
            max_children=max_children,
        )

    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=str(exc),
        ) from exc
