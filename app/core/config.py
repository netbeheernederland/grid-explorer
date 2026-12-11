from pydantic import BaseModel
import os
class Settings(BaseModel):
    app_name="Grid Explorer"
    sparql_endpoint=os.getenv("SPARQL_ENDPOINT","http://oxygraph:7878/query")
settings=Settings()
