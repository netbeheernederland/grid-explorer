import logging

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from app.services.equipment import EquipmentService
from app.services.geographical_location import GeographicalLocationService
from app.services.topology import TopologyService


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/map", tags=["Map"])
templates = Jinja2Templates(directory="app/templates")

EC_PTE_BUS_NAME_MARKER = (
    "urn:uuid:cde68de9-b722-4da5-a6cf-5a72edfa9d09"
)


@router.get("/", response_class=HTMLResponse)
async def map_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="map.html",
        context={
            "is_htmx": request.headers.get("HX-Request") == "true",
        },
    )


@router.get("/substations")
async def substations():
    equipment = EquipmentService()
    geographical_location = GeographicalLocationService()

    substations = await equipment.get_substations()
    locations = await geographical_location.get_locations(
        [substation["id"] for substation in substations]
    )

    substations_by_id = {
        item["id"]: item
        for item in substations
    }

    features = []
    seen = set()

    for location in locations:
        identifier = location["resource"]
        substation = substations_by_id.get(identifier)

        if substation is None:
            continue

        longitude = location["longitude"]
        latitude = location["latitude"]
        key = (identifier, longitude, latitude)

        if key in seen:
            continue

        seen.add(key)

        features.append({
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": [longitude, latitude],
            },
            "properties": {
                "id": identifier,
                "name": substation["name"],
                "voltage_kv": substation["voltage_kv"],
            },
        })

    return {
        "type": "FeatureCollection",
        "features": features,
    }


@router.get("/connections")
async def station_connections():
    topology = TopologyService()
    geographical_location = GeographicalLocationService()

    connections = await topology.get_station_connections()

    station_ids = list({
        station_id
        for connection in connections
        for station_id in (
            connection["station1"]["id"],
            connection["station2"]["id"],
        )
    })

    locations = await geographical_location.get_locations(station_ids)

    station_positions = {}

    for location in locations:
        station_positions.setdefault(
            location["resource"],
            [
                location["longitude"],
                location["latitude"],
            ],
        )

    features = []
    seen = set()

    for connection in connections:
        station1 = connection["station1"]
        station2 = connection["station2"]

        id1 = station1["id"]
        id2 = station2["id"]

        if id1 not in station_positions or id2 not in station_positions:
            continue

        key = tuple(sorted((id1, id2)))

        if key in seen:
            continue

        seen.add(key)

        features.append({
            "type": "Feature",
            "geometry": {
                "type": "LineString",
                "coordinates": [
                    station_positions[id1],
                    station_positions[id2],
                ],
            },
            "properties": {
                "station1": station1["name"],
                "station2": station2["name"],
                "station1_id": id1,
                "station2_id": id2,
            },
        })

    return {
        "type": "FeatureCollection",
        "features": features,
    }


@router.get("/usage-points")
async def usage_points():
    equipment_service = EquipmentService()
    topology_service = TopologyService()
    location_service = GeographicalLocationService()

    # 1. TopologicalNodes ophalen, met behoud van hun Terminal-clusters.
    nodes = await topology_service.get_topological_nodes(
        EC_PTE_BUS_NAME_MARKER
    )

    terminal_count = sum(len(terminals) for terminals in nodes.values())

    logger.info(
        "USAGE POINTS | TopologicalNodes=%d | Terminals=%d",
        len(nodes),
        terminal_count,
    )

    if not nodes:
        logger.warning("USAGE POINTS | Geen TopologicalNodes gevonden")
        return {"type": "FeatureCollection", "features": []}

    # 2. Terminal -> verzameling TopologicalNodes.
    # Een Terminal kan in meerdere TopologicalNodes voorkomen.
    terminal_to_nodes = {}

    for node_id, terminals in nodes.items():
        for terminal in terminals:
            terminal_to_nodes.setdefault(terminal, set()).add(node_id)

    all_terminals = list(terminal_to_nodes)

    # 3. EnergyConsumers per Terminal ophalen.
    conducting_equipment = (
        await equipment_service.get_conducting_equipment(all_terminals)
    )

    energy_consumer_to_nodes = {}

    for item in conducting_equipment:
        node_ids = terminal_to_nodes.get(item["terminal"], set())

        for node_id in node_ids:
            energy_consumer_to_nodes.setdefault(
                item["id"], set()
            ).add(node_id)

    logger.info(
        "USAGE POINTS | ConductingEquipment=%d | EnergyConsumers=%d",
        len(conducting_equipment),
        len(energy_consumer_to_nodes),
    )

    if not energy_consumer_to_nodes:
        logger.warning("USAGE POINTS | Geen EnergyConsumers gevonden")
        return {"type": "FeatureCollection", "features": []}

    # 4. PowerTransformers en Substations per Terminal ophalen.
    power_transformers = (
        await equipment_service.get_power_transformers_by_terminals(
            all_terminals
        )
    )

    substations_by_node = {}

    for item in power_transformers:
        node_ids = terminal_to_nodes.get(item["terminal"], set())

        for node_id in node_ids:
            substations_by_node.setdefault(
                node_id, set()
            ).add(item["substation"])

    logger.info(
        "USAGE POINTS | PowerTransformer rows=%d | Nodes with Substations=%d",
        len(power_transformers),
        len(substations_by_node),
    )

    # 5. EnergyConsumer -> bijbehorende Substations afleiden via alle nodes.
    substations_by_energy_consumer = {}

    for energy_consumer_id, node_ids in energy_consumer_to_nodes.items():
        related_substations = set()

        for node_id in node_ids:
            related_substations.update(
                substations_by_node.get(node_id, set())
            )

        substations_by_energy_consumer[energy_consumer_id] = (
            related_substations
        )

    linked_substation_count = sum(
        len(ids)
        for ids in substations_by_energy_consumer.values()
    )

    logger.info(
        "USAGE POINTS | EnergyConsumers with Substations=%d | Links=%d",
        sum(bool(ids) for ids in substations_by_energy_consumer.values()),
        linked_substation_count,
    )

    # 6. UsagePoints ophalen en beperken tot de gevonden EnergyConsumers.
    all_usage_points = await equipment_service.get_usage_points()

    selected_usage_points = [
        item
        for item in all_usage_points
        if item["energy_consumer"] in energy_consumer_to_nodes
    ]

    logger.info(
        "USAGE POINTS | All UsagePoints=%d | Matching UsagePoints=%d",
        len(all_usage_points),
        len(selected_usage_points),
    )

    if not selected_usage_points:
        logger.warning(
            "USAGE POINTS | Geen UsagePoints gekoppeld aan gevonden EnergyConsumers"
        )
        return {"type": "FeatureCollection", "features": []}

    # 7. Alleen de werkelijk gekoppelde Substations ophalen.
    all_substation_ids = {
        substation_id
        for substation_ids in substations_by_energy_consumer.values()
        for substation_id in substation_ids
    }

    substations_by_id = {}

    if all_substation_ids:
        substations = await equipment_service.get_substations()

        substations_by_id = {
            item["id"]: item
            for item in substations
            if item["id"] in all_substation_ids
        }

    logger.info(
        "USAGE POINTS | Requested Substations=%d | Found Substations=%d",
        len(all_substation_ids),
        len(substations_by_id),
    )

    # 8. Locaties van de EnergyConsumers ophalen.
    locations = await location_service.get_locations(
        list(energy_consumer_to_nodes)
    )

    locations_by_resource = {
        item["resource"]: item
        for item in locations
    }

    location_matches = (
        set(energy_consumer_to_nodes)
        & set(locations_by_resource)
    )

    logger.info(
        "USAGE POINTS | Locations=%d | EnergyConsumer location matches=%d",
        len(locations),
        len(location_matches),
    )

    # 9. GeoJSON-features per UsagePoint samenstellen.
    features = []
    skipped_without_location = 0

    for item in selected_usage_points:
        energy_consumer_id = item["energy_consumer"]
        location = locations_by_resource.get(energy_consumer_id)

        if not location:
            skipped_without_location += 1
            continue

        related_substations = [
            {
                "id": substation_id,
                "name": substations_by_id[substation_id]["name"],
            }
            for substation_id in sorted(
                substations_by_energy_consumer.get(
                    energy_consumer_id, set()
                )
            )
            if substation_id in substations_by_id
        ]

        features.append({
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": [
                    location["longitude"],
                    location["latitude"],
                ],
            },
            "properties": {
                "id": item["id"],
                "name": item["name"],
                "energy_consumer": energy_consumer_id,
                "substations": related_substations,
            },
        })

    logger.info(
        "USAGE POINTS | Features=%d | Skipped without location=%d",
        len(features),
        skipped_without_location,
    )

    return {
        "type": "FeatureCollection",
        "features": features,
    }
