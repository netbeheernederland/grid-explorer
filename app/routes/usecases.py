from fastapi import APIRouter, Request
from fastapi.templating import Jinja2Templates
router=APIRouter()
templates=Jinja2Templates(directory="app/templates")
@router.get("/usecase/{id}")
async def render_usecase(request:Request,id:str):
    return templates.TemplateResponse(request=request,name="usecase_placeholder.html",context={"usecase":id})
