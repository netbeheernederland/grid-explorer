from app.core.config import settings
from app.core.sparql import SparqlService


class EquipmentService:

    def __init__(self):
        self.sparql = SparqlService(settings.sparql_endpoint)

    async def get_substations(self):
        result = await self.sparql.execute(
            "equipment/substations"
        )

        substations = []

        for binding in result["results"]["bindings"]:
            identifier = binding["substation"]["value"]

            substations.append({
                "id": identifier,
                "name": binding.get("name", {}).get(
                    "value", identifier
                ),
            })

        return substations
