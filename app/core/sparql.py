import json
import logging
import math
import time
from datetime import datetime
from pathlib import Path

import httpx


logger = logging.getLogger("uvicorn.error")


class URIRef(str):
    """Mark a string as a SPARQL IRI instead of a literal."""


def serialize_parameter(value) -> str:
    """Serialize a Python value as a SPARQL term."""

    if isinstance(value, URIRef):
        return f"<{value}>"

    if isinstance(value, bool):
        return "true" if value else "false"

    if isinstance(value, int):
        return str(value)

    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("SPARQL float must be finite")
        return repr(value)

    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)

    if isinstance(value, (list, tuple)):
        return " ".join(
            serialize_parameter(item)
            for item in value
        )

    raise TypeError(
        f"Unsupported SPARQL parameter type: {type(value).__name__}"
    )


class SparqlService:

    QUERY_DIR = Path(__file__).resolve().parent.parent / "queries"

    def __init__(self, endpoint: str):
        self.endpoint = endpoint

    async def query(self, sparql: str, name: str = "<inline>"):

        start = datetime.now().astimezone()
        timer = time.perf_counter()

        logger.info(
            "SPARQL START | query=%s | start=%s",
            name,
            start.isoformat(timespec="milliseconds"),
        )
        # logger.info(sparql)

        try:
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
                result = response.json()

            end = datetime.now().astimezone()
            duration = (time.perf_counter() - timer) * 1000

            logger.info(
                "SPARQL END | query=%s | end=%s | duration=%.2f ms",
                name,
                end.isoformat(timespec="milliseconds"),
                duration,
            )

            return result

        except Exception:
            end = datetime.now().astimezone()
            duration = (time.perf_counter() - timer) * 1000

            logger.exception(
                "SPARQL FAILED | query=%s | end=%s | duration=%.2f ms",
                name,
                end.isoformat(timespec="milliseconds"),
                duration,
            )

            raise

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

            sparql = sparql.replace(
                placeholder,
                serialize_parameter(value),
            )

        if "{{" in sparql or "}}" in sparql:
            raise ValueError("Unresolved SPARQL parameter")

        return await self.query(sparql, name=name)
