import json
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

    async def execute(self, name: str, parameters: dict | None = None):
        if not name.endswith(".sparql"):
            name += ".sparql"

        query_file = (self.QUERY_DIR / name).resolve()

        if not query_file.is_relative_to(self.QUERY_DIR.resolve()):
            raise ValueError("Invalid SPARQL query path")

        if not query_file.is_file():
            raise FileNotFoundError(
                f"SPARQL query not found: {name}"
            )

        sparql = query_file.read_text(encoding="utf-8")

        for key, value in (parameters or {}).items():
            placeholder = "{{" + key + "}}"

            if placeholder not in sparql:
                raise ValueError(
                    f"Unknown SPARQL parameter: {key}"
                )

            if isinstance(value, (list, tuple)):
                replacement = " ".join(
                    json.dumps(str(item), ensure_ascii=False)
                    for item in value
                )
            else:
                replacement = json.dumps(
                    str(value),
                    ensure_ascii=False,
                )

            sparql = sparql.replace(placeholder, replacement)

        if "{{" in sparql or "}}" in sparql:
            raise ValueError("Unresolved SPARQL parameter")

        return await self.query(sparql)
