from fastapi import APIRouter, Request
from fastapi.templating import Jinja2Templates
from app.core.usecase_registry import registry
router=APIRouter()
templates=Jinja2Templates(directory="app/templates")
@router.get("/")
async def home(request: Request):
    return templates.TemplateResponse(request=request,name="home.html",context={"usecases":registry.usecases})
