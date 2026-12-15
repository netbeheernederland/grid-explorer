from app.core.config import settings
from app.core.sparql import SparqlService, URIRef


class TopologyService:

    def __init__(self):
        self.sparql = SparqlService(settings.sparql_endpoint)

    async def get_station_connections(self):
        result = await self.sparql.execute(
            "topology/station_connections"
        )

        connections = []

        for binding in result["results"]["bindings"]:
            station1 = binding["station1"]["value"]
            station2 = binding["station2"]["value"]

            connections.append({
                "node": binding["node"]["value"],
                "station1": {
                    "id": station1,
                    "name": binding.get(
                        "station1_name", {}
                    ).get("value", station1),
                },
                "station2": {
                    "id": station2,
                    "name": binding.get(
                        "station2_name", {}
                    ).get("value", station2),
                },
                "transformer1": binding["transformer1"]["value"],
                "transformer2": binding["transformer2"]["value"],
            })

        return connections

    async def get_topological_nodes(self, bus_name_marker: str):
        result = await self.sparql.execute(
            "topology/topological_node_terminals",
            parameters={
                "bus_name_marker": URIRef(bus_name_marker),
            },
        )

        nodes = {}

        for binding in result["results"]["bindings"]:
            node_id = binding["topological_node"]["value"]
            terminal_id = binding["terminal"]["value"]

            nodes.setdefault(node_id, []).append(terminal_id)

        return nodes
