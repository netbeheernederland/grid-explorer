import httpx
class SparqlService:
    def __init__(self,endpoint:str): self.endpoint=endpoint
    async def query(self,sparql:str):
        async with httpx.AsyncClient() as client:
            r=await client.post(self.endpoint,headers={"Accept":"application/sparql-results+json"},content=sparql)
            r.raise_for_status(); return r.json()
