from app.core.config import settings
from app.services.sparql import SparqlService


async def get_substations():

    sparql = SparqlService(settings.sparql_endpoint)

    result = await sparql.execute("substations")

    features = []
    seen = set()

    for binding in result["results"]["bindings"]:

        try:
            longitude = float(binding["x"]["value"])
            latitude = float(binding["y"]["value"])
            identifier = binding["substation"]["value"]
        except (KeyError, ValueError, TypeError):
            continue

        if not (-180 <= longitude <= 180 and -90 <= latitude <= 90):
            continue

        key = (identifier, longitude, latitude)

        if key in seen:
            continue

        seen.add(key)

        features.append({
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": [
                    longitude,
                    latitude,
                ],
            },
            "properties": {
                "id": identifier,
                "name": binding.get("name", {}).get(
                    "value", identifier
                ),
            },
        })

    return {
        "type": "FeatureCollection",
        "features": features,
    }
