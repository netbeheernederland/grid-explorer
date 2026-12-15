from app.core.config import settings
from app.core.sparql import SparqlService, URIRef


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
                "name": binding.get(
                    "name", {}
                ).get("value", identifier),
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
                "name": binding.get(
                    "name", {}
                ).get("value", ""),
                "energy_consumer": binding[
                    "energy_consumer"
                ]["value"],
            })

        return usage_points

    async def get_conducting_equipment(self, terminals):
        if not terminals:
            return []

        result = await self.sparql.execute(
            "equipment/equipment_by_terminals",
            parameters={
                "terminal_ids": [
                    URIRef(terminal)
                    for terminal in terminals
                ],
            }
        )

        return [
            {
                "terminal": binding["terminal"]["value"],
                "id": binding["equipment"]["value"],
                "type": binding["equipment_type"]["value"],
                "substation": binding.get(
                    "substation", {}
                ).get("value"),
            }
            for binding in result["results"]["bindings"]
        ]

    async def get_power_transformers_by_terminals(self, terminals):
        if not terminals:
            return []

        result = await self.sparql.execute(
            "equipment/power_transformers_by_terminals",
            parameters={
                "terminal_ids": [
                    URIRef(terminal)
                    for terminal in terminals
                ],
            }
        )

        return [
            {
                "terminal": binding["terminal"]["value"],
                "id": binding["equipment"]["value"],
                "substation": binding["substation"]["value"],
            }
            for binding in result["results"]["bindings"]
        ]
