from collections import defaultdict

from app.core.config import settings
from app.core.sparql import SparqlService, URIRef


CIM_NAMESPACE = "https://cim.ucaiug.io/ns#"

DEFAULT_MAX_CHILDREN = 5

HIDDEN_TYPES = {
    "cim:Terminal",
    "cim:ConnectivityNode",
}

LABEL_VALUE_FIELDS = (
    "end_number",
    "active_power",
    "analog_value",
    "postal_code",
    "street_number",
    "voltage",
)


def compact_type(value):
    if not value:
        return None

    if value.startswith(CIM_NAMESPACE):
        return f"cim:{value[len(CIM_NAMESPACE):]}"

    return value


def normalize_level(level):
    if isinstance(level, str):
        return {level}

    return set(level)


def preferred_type(types):
    cim_types = [
        value
        for value in types
        if value and value.startswith("cim:")
    ]

    if cim_types:
        return cim_types[0]

    return types[0] if types else None


class TreeService:

    def __init__(self):
        self.sparql = SparqlService(settings.sparql_endpoint)

    async def get_node_details(self, resource_id):
        result = await self.sparql.execute(
            "tree/node_details",
            parameters={
                "resource_id": URIRef(resource_id),
            },
        )

        bindings = result["results"]["bindings"]

        types = list(dict.fromkeys(
            compact_type(binding["type"]["value"])
            for binding in bindings
            if binding.get("type")
        ))

        names = list(dict.fromkeys(
            binding["name"]["value"]
            for binding in bindings
            if binding.get("name")
        ))

        values = {
            field: self._first_binding_value(bindings, field)
            for field in LABEL_VALUE_FIELDS
        }

        node_type = preferred_type(types)
        name = names[0] if names else None

        label = self._label(
            resource_id=resource_id,
            resource_type=node_type,
            name=name,
            values=values,
        )

        return {
            "id": resource_id,
            "type": node_type,
            "types": types,
            "name": name or resource_id[-8:],
            "values": values,
            "label": label,
        }

    @staticmethod
    def _first_binding_value(bindings, field):
        for binding in bindings:
            value = binding.get(field, {}).get("value")
            if value is not None and value != "":
                return value

        return None

    async def get_relationships(
        self,
        resource_id,
        max_children=DEFAULT_MAX_CHILDREN,
    ):
        result = await self.sparql.execute(
            "tree/direct_relationships",
            parameters={
                "resource_id": URIRef(resource_id),
                "max_children": max(1, int(max_children)),
            },
        )

        grouped = defaultdict(lambda: {
            "types": set(),
            "names": set(),
            "is_resource": False,
        })

        for binding in result["results"]["bindings"]:
            related_binding = binding["related"]
            related = related_binding["value"]
            direction = binding["direction"]["value"]
            predicate = binding["predicate"]["value"]

            key = (direction, predicate, related)

            item = grouped[key]
            item["is_resource"] = related_binding["type"] == "uri"

            related_type = binding.get("related_type", {}).get("value")
            if related_type:
                item["types"].add(compact_type(related_type))

            related_name = binding.get("related_name", {}).get("value")
            if related_name:
                item["names"].add(related_name)

        relationships = []

        for (direction, predicate, related), item in grouped.items():
            types = sorted(item["types"])
            names = sorted(item["names"])
            node_type = preferred_type(types)

            relationships.append({
                "direction": direction,
                "predicate": predicate,
                "related": related,
                "related_type": node_type,
                "related_types": types,
                "related_name": names[0] if names else None,
                "is_resource": item["is_resource"],
            })

        relationships.sort(
            key=lambda item: (
                item["direction"],
                item["predicate"],
                item["related"],
            )
        )

        return relationships

    async def get_children(
        self,
        resource_id,
        mode="free",
        pattern=None,
        level=0,
        visited=None,
        hide_connectivity=True,
        max_children=DEFAULT_MAX_CHILDREN,
    ):
        if mode not in {"free", "pattern"}:
            raise ValueError(f"Unknown tree mode: {mode}")

        visited = set(visited or [])
        visited.add(resource_id)

        relationships = await self.get_relationships(
            resource_id,
            max_children=max_children,
        )

        if mode == "free":
            return await self._free_children(relationships, visited)

        if not pattern:
            raise ValueError("A pattern is required in pattern mode")

        return await self._pattern_children(
            relationships=relationships,
            pattern=pattern,
            level=level,
            visited=visited,
            hide_connectivity=hide_connectivity,
            max_children=max_children,
        )

    async def _free_children(self, relationships, visited):
        children = []

        for relationship in relationships:
            if not relationship["is_resource"]:
                continue

            cim_types = [
                value
                for value in relationship["related_types"]
                if value and value.startswith("cim:")
            ]

            if not cim_types:
                continue

            related = relationship["related"]
            reference = related in visited

            if reference:
                details = {
                    "type": relationship["related_type"],
                    "types": relationship["related_types"],
                    "name": relationship["related_name"] or related[-8:],
                    "values": {},
                    "label": self._label(
                        resource_id=related,
                        resource_type=relationship["related_type"],
                        name=relationship["related_name"],
                    ),
                }
            else:
                details = await self.get_node_details(related)

            children.append({
                **relationship,
                "related_type": details["type"],
                "related_types": details["types"],
                "related_name": details["name"],
                "id": related,
                "type": details["type"],
                "types": details["types"],
                "name": details["name"],
                "values": details["values"],
                "label": details["label"],
                "reference": reference,
                "level": None,
                "via": [],
                "children_loaded": False,
            })

        return children

    async def _pattern_children(
        self,
        relationships,
        pattern,
        level,
        visited,
        hide_connectivity,
        max_children,
    ):
        next_level = level + 1

        if next_level >= len(pattern):
            return []

        allowed_types = normalize_level(pattern[next_level])
        children = []

        for relationship in relationships:
            if not relationship["is_resource"]:
                continue

            related = relationship["related"]

            matching_types = (
                set(relationship["related_types"])
                .intersection(allowed_types)
            )

            if not matching_types:
                continue

            reference = related in visited

            node_type = preferred_type(sorted(matching_types))

            if reference:
                children.append({
                    **relationship,
                    "id": related,
                    "type": node_type,
                    "types": sorted(matching_types),
                    "name": relationship["related_name"] or related[-8:],
                    "values": {},
                    "label": self._label(
                        resource_id=related,
                        resource_type=node_type,
                        name=relationship["related_name"],
                    ),
                    "reference": True,
                    "level": next_level,
                    "via": [],
                    "children_loaded": False,
                })
                continue

            hidden = (
                hide_connectivity
                and bool(matching_types.intersection(HIDDEN_TYPES))
            )

            next_visited = visited | {related}

            if hidden:
                next_relationships = await self.get_relationships(
                    related,
                    max_children=max_children,
                )

                descendants = await self._pattern_children(
                    relationships=next_relationships,
                    pattern=pattern,
                    level=next_level,
                    visited=next_visited,
                    hide_connectivity=hide_connectivity,
                    max_children=max_children,
                )

                children.extend(descendants)
                continue

            details = await self.get_node_details(related)

            children.append({
                **relationship,
                "id": related,
                "type": details["type"],
                "types": details["types"],
                "name": details["name"],
                "values": details["values"],
                "label": details["label"],
                "reference": False,
                "level": next_level,
                "via": [],
                "children_loaded": False,
            })

        return children

    @staticmethod
    def _label(resource_id, resource_type=None, name=None, values=None):
        values = values or {}

        display_name = name or resource_id[-8:]

        value = next(
            (
                values.get(field)
                for field in LABEL_VALUE_FIELDS
                if values.get(field) not in (None, "")
            ),
            None,
        )

        if value is not None:
            display_name = f"|{value}| {display_name}"

        node_type = (
            resource_type.removeprefix("cim:")
            if resource_type
            else "Unknown"
        )

        identifier = resource_id[-8:]

        return f"[{node_type}] {display_name} ({identifier})"
