import httpx


class SparqlService:
    def __init__(self, endpoint: str):
        self.endpoint = endpoint

    async def query(self, sparql: str):
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.post(
                self.endpoint,
                headers={
                    "Content-Type": "application/sparql-query",
                    "Accept": "application/sparql-results+json",
                },
                content=sparql,
            )
            response.raise_for_status()
            return response.json()
