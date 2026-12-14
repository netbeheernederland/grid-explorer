from pathlib import Path

import httpx


class SparqlService:

    QUERY_DIR = Path(__file__).resolve().parent.parent / "queries"

    def __init__(self, endpoint: str):
        self.endpoint = endpoint

    async def query(self, sparql: str):
        async with httpx.AsyncClient(timeout=30.0) as client:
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

    async def execute(self, name: str):
        if not name.endswith(".sparql"):
            name += ".sparql"

        # Only allow query files directly inside QUERY_DIR.
        if Path(name).name != name:
            raise ValueError("Invalid SPARQL query name")

        query_file = self.QUERY_DIR / name

        if not query_file.is_file():
            raise FileNotFoundError(
                f"SPARQL query not found: {name}"
            )

        sparql = query_file.read_text(encoding="utf-8")

        return await self.query(sparql)
