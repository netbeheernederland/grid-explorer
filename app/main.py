from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from app.core.config import settings
from app.routes.home import router as home_router
from app.routes.usecases import router as usecase_router
app=FastAPI(title=settings.app_name)
app.mount("/static",StaticFiles(directory="app/static"),name="static")
app.include_router(home_router)
app.include_router(usecase_router)
