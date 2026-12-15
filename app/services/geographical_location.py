from app.core.config import settings
from app.core.sparql import SparqlService, URIRef


class GeographicalLocationService:

    def __init__(self):
        self.sparql = SparqlService(settings.sparql_endpoint)

    async def get_locations(self, power_system_resource_ids: list[str]):
        if not power_system_resource_ids:
            return []

        result = await self.sparql.execute(
            "geographical_location/resource_locations",
            parameters={
                "power_system_resources": [
                    URIRef(resource_id)
                    for resource_id in power_system_resource_ids
                ],
            },
        )

        locations = []

        for binding in result["results"]["bindings"]:
            try:
                longitude = float(binding["x"]["value"])
                latitude = float(binding["y"]["value"])
            except (KeyError, ValueError, TypeError):
                continue

            if not (-180 <= longitude <= 180 and -90 <= latitude <= 90):
                continue

            locations.append({
                "resource": binding["power_system_resource"]["value"],
                "location": binding["location"]["value"],
                "position": binding["position"]["value"],
                "longitude": longitude,
                "latitude": latitude,
            })

        return locations
