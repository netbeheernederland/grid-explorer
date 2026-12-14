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

            voltage = binding.get("voltage_kv", {}).get("value")

            substations.append({
                "id": identifier,
                "name": binding.get("name", {}).get(
                    "value", identifier
                ),
                "voltage_kv": float(voltage) if voltage else None,
            })

        return substations

    async def get_usage_points(self):
        result = await self.sparql.execute(
            "equipment/usage_points"
        )

        usage_points = []

        for binding in result["results"]["bindings"]:
            usage_points.append({
                "id": binding["usage_point"]["value"],
                "name": binding.get("name", {}).get(
                    "value", ""
                ),
                "ean": binding.get("ean", {}).get(
                    "value"
                ),
                "energy_consumer": binding[
                    "energy_consumer"
                ]["value"],
            })

        return usage_points
