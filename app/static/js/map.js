let map = null;

function initializeMap() {
    const element = document.getElementById("map");
    if (!element) return;

    if (map) {
        map.remove();
        map = null;
    }

    map = L.map("map").setView([52.1, 5.2], 8);

    L.tileLayer(
        "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
        {
            maxZoom: 19,
            attribution: "&copy; OpenStreetMap contributors"
        }
    ).addTo(map);

    const status = document.getElementById("map-status");

    Promise.all([
        fetch("/map/substations").then(response => {
            if (!response.ok) {
                throw new Error(`Substations: HTTP ${response.status}`);
            }
            return response.json();
        }),
        fetch("/map/connections").then(response => {
            if (!response.ok) {
                throw new Error(`Connections: HTTP ${response.status}`);
            }
            return response.json();
        }),
        fetch("/map/usage-points").then(response => {
            if (!response.ok) {
                throw new Error(`Usage points: HTTP ${response.status}`);
            }
            return response.json();
        })
    ])
    .then(([substations, connections, usagePoints]) => {
        if (!element.isConnected) return;

        const enabledVoltages = new Set([10, 20, 25]);
        const markerLayer = L.featureGroup().addTo(map);

        const usagePointLayer = L.markerClusterGroup({
            showCoverageOnHover: false,
            spiderfyOnMaxZoom: true,
            disableClusteringAtZoom: 16,
            maxClusterRadius: 60,
            iconCreateFunction: function(cluster) {
                const count = cluster.getChildCount();

                return L.divIcon({
                    html: `<div class="usage-point-cluster">${count}</div>`,
                    className: "usage-point-cluster-wrapper",
                    iconSize: [40, 40]
                });
            }
        }).addTo(map);

        // Contains only the connections belonging to the current selection.
        const routeLayer = L.layerGroup().addTo(map);

        const markers = new Map();
        const usagePointMarkers = [];
        const stationFeatures = new Map();

        let selectedStationId = null;
        let selectedUsagePointId = null;

        substations.features.forEach(feature => {
            stationFeatures.set(feature.properties.id, feature);
        });

        function stationColor(voltage) {
            if (voltage === 25) return "#7c3aed";
            if (voltage === 20) return "#2563eb";
            if (voltage === 10) return "#059669";
            return "#6b7280";
        }

        function visibleStationIds() {
            return new Set(
                substations.features
                    .filter(feature =>
                        enabledVoltages.has(
                            Number(feature.properties.voltage_kv)
                        )
                    )
                    .map(feature => feature.properties.id)
            );
        }

        function stationVoltage(stationId) {
            const feature = stationFeatures.get(stationId);

            if (!feature) return null;

            const voltage = Number(feature.properties.voltage_kv);

            return Number.isFinite(voltage) ? voltage : null;
        }

        function stationLatLng(stationId) {
            const feature = stationFeatures.get(stationId);

            if (!feature) return null;

            const coordinates = feature.geometry.coordinates;

            return L.latLng(coordinates[1], coordinates[0]);
        }

        // Build an adjacency list from the existing Substation connections.
        function buildAdjacency(visibleIds) {
            const adjacency = new Map();

            connections.features.forEach(feature => {
                const properties = feature.properties;
                const station1 = properties.station1_id;
                const station2 = properties.station2_id;

                if (
                    !visibleIds.has(station1) ||
                    !visibleIds.has(station2)
                ) {
                    return;
                }

                if (!adjacency.has(station1)) {
                    adjacency.set(station1, []);
                }

                if (!adjacency.has(station2)) {
                    adjacency.set(station2, []);
                }

                adjacency.get(station1).push({
                    stationId: station2,
                    feature
                });

                adjacency.get(station2).push({
                    stationId: station1,
                    feature
                });
            });

            return adjacency;
        }

        // Follow connections only towards a strictly higher voltage level.
        // All branches and all reachable higher levels are retained.
        function findHigherVoltageChain(rootIds, visibleIds) {
            const adjacency = buildAdjacency(visibleIds);
            const visited = new Set();
            const selectedConnections = new Map();
            const queue = [];

            rootIds.forEach(rootId => {
                if (visibleIds.has(rootId) && !visited.has(rootId)) {
                    visited.add(rootId);
                    queue.push(rootId);
                }
            });

            while (queue.length > 0) {
                const currentId = queue.shift();
                const currentVoltage = stationVoltage(currentId);

                if (currentVoltage === null) continue;

                const neighbours = adjacency.get(currentId) || [];

                neighbours.forEach(({ stationId, feature }) => {
                    const neighbourVoltage = stationVoltage(stationId);

                    if (
                        neighbourVoltage === null ||
                        neighbourVoltage <= currentVoltage
                    ) {
                        return;
                    }

                    const p = feature.properties;
                    const connectionKey = [
                        p.station1_id,
                        p.station2_id
                    ].sort().join("|");

                    selectedConnections.set(connectionKey, feature);

                    if (!visited.has(stationId)) {
                        visited.add(stationId);
                        queue.push(stationId);
                    }
                });
            }

            return {
                stationIds: visited,
                connections: Array.from(selectedConnections.values())
            };
        }

        function clearRoutes() {
            routeLayer.clearLayers();
        }

        function drawHigherVoltageConnections(rootIds, visibleIds) {
            const chain = findHigherVoltageChain(rootIds, visibleIds);

            chain.connections.forEach(feature => {
                L.geoJSON(feature, {
                    style: {
                        color: "#2563eb",
                        weight: 4,
                        opacity: 0.9
                    },
                    onEachFeature: function(connection, layer) {
                        const p = connection.properties;

                        const popup = document.createElement("div");
                        const title = document.createElement("strong");
                        const details = document.createElement("div");

                        title.textContent =
                            `${p.station1} – ${p.station2}`;

                        details.textContent =
                            `${stationVoltage(p.station1_id)} kV – ` +
                            `${stationVoltage(p.station2_id)} kV`;

                        popup.append(title, details);
                        layer.bindPopup(popup);
                    }
                }).addTo(routeLayer);
            });

            return chain.stationIds;
        }

        function drawUsagePointConnections(usagePoint) {
            const properties = usagePoint.properties;
            const coordinates = usagePoint.geometry.coordinates;
            const usagePointLatLng = L.latLng(
                coordinates[1],
                coordinates[0]
            );

            const relatedSubstations = properties.substations || [];
            const visibleIds = visibleStationIds();
            const rootIds = [];

            relatedSubstations.forEach(substation => {
                const stationId = substation.id;

                if (!visibleIds.has(stationId)) return;

                const stationPosition = stationLatLng(stationId);

                if (!stationPosition) return;

                rootIds.push(stationId);

                // Orange line: UsagePoint to its directly associated Substation.
                L.polyline(
                    [usagePointLatLng, stationPosition],
                    {
                        color: "#f59e0b",
                        weight: 4,
                        opacity: 1,
                        dashArray: "7, 5"
                    }
                ).addTo(routeLayer);
            });

            return drawHigherVoltageConnections(rootIds, visibleIds);
        }

        function updateUsagePoints() {
            usagePointMarkers.forEach(item => {
                const selected =
                    item.id === selectedUsagePointId;

                item.marker.setStyle({
                    radius: selected ? 8 : 5,
                    fillColor: "#f59e0b",
                    color: selected ? "#7c2d12" : "#ffffff",
                    weight: selected ? 3 : 1.5,
                    fillOpacity: 1,
                    opacity: 1
                });
            });
        }

        function updateMarkers() {
            markerLayer.clearLayers();

            const visibleIds = visibleStationIds();

            if (
                selectedStationId &&
                !visibleIds.has(selectedStationId)
            ) {
                selectedStationId = null;
            }

            clearRoutes();

            let routeStationIds = new Set();

            if (selectedUsagePointId !== null) {
                const selectedUsagePoint = usagePoints.features.find(
                    feature => feature.properties.id === selectedUsagePointId
                );

                if (selectedUsagePoint) {
                    routeStationIds = drawUsagePointConnections(
                        selectedUsagePoint
                    );
                } else {
                    selectedUsagePointId = null;
                }
            } else if (selectedStationId !== null) {
                routeStationIds = drawHigherVoltageConnections(
                    [selectedStationId],
                    visibleIds
                );
            }

            substations.features.forEach(feature => {
                const id = feature.properties.id;

                if (!visibleIds.has(id)) return;

                const marker = markers.get(id);

                if (id === selectedStationId) {
                    marker.setRadius(8);
                } else if (routeStationIds.has(id)) {
                    marker.setRadius(7);
                } else {
                    marker.setRadius(5);
                }

                marker.addTo(markerLayer);
            });

            updateUsagePoints();
        }

        // Substation markers
        substations.features.forEach(feature => {
            const voltage = Number(feature.properties.voltage_kv);

            const marker = L.circleMarker(
                [
                    feature.geometry.coordinates[1],
                    feature.geometry.coordinates[0]
                ],
                {
                    radius: 5,
                    color: "#ffffff",
                    weight: 1.5,
                    fillColor: stationColor(voltage),
                    fillOpacity: 1
                }
            );

            const popup = document.createElement("div");
            const name = document.createElement("strong");
            const voltageText = document.createElement("div");
            const id = document.createElement("div");

            name.textContent = feature.properties.name;

            voltageText.textContent =
                feature.properties.voltage_kv !== null
                    ? `Highest voltage: ${feature.properties.voltage_kv} kV`
                    : "Voltage unknown";

            id.textContent = feature.properties.id;

            popup.append(name, voltageText, id);
            marker.bindPopup(popup);

            marker.on("click", function() {
                const stationId = feature.properties.id;

                selectedStationId =
                    selectedStationId === stationId
                        ? null
                        : stationId;

                selectedUsagePointId = null;

                updateMarkers();
            });

            markers.set(feature.properties.id, marker);
        });

        // UsagePoint markers and their Substation relationships
        usagePoints.features.forEach(feature => {
            const coordinates = feature.geometry.coordinates;
            const properties = feature.properties;
            const relatedSubstations = properties.substations || [];

            const marker = L.circleMarker(
                [coordinates[1], coordinates[0]],
                {
                    radius: 5,
                    color: "#ffffff",
                    weight: 1.5,
                    fillColor: "#f59e0b",
                    fillOpacity: 1
                }
            );

            const popup = document.createElement("div");
            const name = document.createElement("strong");
            const id = document.createElement("div");
            const substationTitle = document.createElement("div");

            name.textContent = properties.name || "Overdrachtspunt";
            id.textContent = properties.id;
            substationTitle.textContent = "Connected substations:";

            popup.append(name, id, substationTitle);

            if (relatedSubstations.length > 0) {
                const list = document.createElement("ul");

                relatedSubstations.forEach(substation => {
                    const item = document.createElement("li");
                    item.textContent = substation.name;
                    list.appendChild(item);
                });

                popup.appendChild(list);
            } else {
                const none = document.createElement("div");
                none.textContent = "No connected substations";
                popup.appendChild(none);
            }

            marker.bindPopup(popup);

            marker.on("click", function() {
                const usagePointId = properties.id;

                selectedUsagePointId =
                    selectedUsagePointId === usagePointId
                        ? null
                        : usagePointId;

                selectedStationId = null;

                updateMarkers();
            });

            usagePointLayer.addLayer(marker);

            usagePointMarkers.push({
                id: properties.id,
                marker
            });
        });

        // Map filter control
        const MapFilter = L.Control.extend({
            options: {
                position: "topright"
            },

            onAdd: function() {
                const container = L.DomUtil.create(
                    "div",
                    "leaflet-bar leaflet-control"
                );

                container.style.background = "#ffffff";
                container.style.padding = "10px 12px";
                container.style.lineHeight = "1.8";
                container.style.minWidth = "145px";

                const title = document.createElement("strong");
                title.textContent = "Map layers";
                container.appendChild(title);

                [25, 20, 10].forEach(voltage => {
                    const label = document.createElement("label");

                    label.style.display = "block";
                    label.style.whiteSpace = "nowrap";
                    label.style.cursor = "pointer";
                    label.style.color = stationColor(voltage);

                    const checkbox = document.createElement("input");

                    checkbox.type = "checkbox";
                    checkbox.checked = true;
                    checkbox.style.marginRight = "6px";

                    checkbox.addEventListener("change", function() {
                        if (this.checked) {
                            enabledVoltages.add(voltage);
                        } else {
                            enabledVoltages.delete(voltage);
                        }

                        updateMarkers();
                    });

                    label.append(checkbox, `${voltage} kV`);
                    container.appendChild(label);
                });

                const usageLabel = document.createElement("label");

                usageLabel.style.display = "block";
                usageLabel.style.whiteSpace = "nowrap";
                usageLabel.style.cursor = "pointer";
                usageLabel.style.color = "#d97706";

                const usageCheckbox = document.createElement("input");

                usageCheckbox.type = "checkbox";
                usageCheckbox.checked = true;
                usageCheckbox.style.marginRight = "6px";

                usageCheckbox.addEventListener("change", function() {
                    if (this.checked) {
                        usagePointLayer.addTo(map);
                    } else {
                        map.removeLayer(usagePointLayer);
                    }
                });

                usageLabel.append(usageCheckbox, "Overdrachtspunten");
                container.appendChild(usageLabel);

                L.DomEvent.disableClickPropagation(container);
                L.DomEvent.disableScrollPropagation(container);

                return container;
            }
        });

        map.addControl(new MapFilter);

        updateMarkers();

        if (markerLayer.getLayers().length > 0) {
            map.fitBounds(markerLayer.getBounds());
        }

        status.textContent =
            `${substations.features.length} substations found; ` +
            `${connections.features.length} connections available; ` +
            `${usagePoints.features.length} usage points found`;
    })
    .catch(error => {
        if (element.isConnected) {
            status.textContent = `Error loading map: ${error.message}`;
        }
    });

    setTimeout(() => {
        if (element.isConnected) {
            map.invalidateSize();
        }
    }, 100);
}

document.addEventListener("DOMContentLoaded", initializeMap);

document.addEventListener("htmx:afterSwap", function(event) {
    if (event.detail.target.id === "content") {
        initializeMap();
    }
});
