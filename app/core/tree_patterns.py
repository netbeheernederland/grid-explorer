"""Predefined CIM traversal patterns for the Tree Explorer."""

TREE_PATTERNS = {
    "PT": {
        "label": "PowerTransformer",
        "description": "Explore a PowerTransformer through its topological connections.",
        "levels": [
            "cim:PowerTransformer",
            "cim:PowerTransformerEnd",
            "cim:Terminal",
            "cim:TopologicalNode",
            "cim:Terminal",
            "cim:PowerTransformerEnd",
            "cim:PowerTransformer",
        ],
    },
    "SS2": {
        "label": "Substation",
        "description": "Explore a Substation and its associated equipment and voltage levels.",
        "levels": [
            "cim:Substation",
            ["cim:PowerTransformer", "cim:VoltageLevel"],
            ["cim:PowerTransformerEnd", "cim:BaseVoltage"],
            "cim:Terminal",
            "cim:ConnectivityNode",
            "cim:VoltageLevel",
            ["cim:BaseVoltage", "cim:EnergyConsumer"],
        ],
    },
}


def get_tree_patterns():
    """Return all predefined tree patterns."""
    return TREE_PATTERNS


def get_tree_pattern(pattern_id: str):
    """Return a pattern by its identifier."""
    try:
        return TREE_PATTERNS[pattern_id]
    except KeyError:
        raise ValueError(f"Unknown tree pattern: {pattern_id}") from None
