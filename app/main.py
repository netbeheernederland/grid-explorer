from fastapi import FastAPI

from fastapi.staticfiles import StaticFiles

from app.core.config import settings

from app.routes.home import router as home_router

from app.routes.health import router as health_router

from app.routes.map.router import router as map_router

from app.routes.sparql import router as sparql_router

from app.routes.tree.router import router as tree_router


app = FastAPI(
    title=settings.app_name
)


@app.get("/health")
async def health():

    return {
        "status": "ok",
        "application": settings.app_name
    }


app.mount(
    "/static",
    StaticFiles(directory="app/static"),
    name="static"
)

app.include_router(home_router)

app.include_router(health_router)

app.include_router(map_router)

app.include_router(sparql_router)

app.include_router(tree_router)
