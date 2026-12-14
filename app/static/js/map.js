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
            if (!response.ok) throw new Error(`Substations: HTTP ${response.status}`);
            return response.json();
        }),
        fetch("/map/connections").then(response => {
            if (!response.ok) throw new Error(`Connections: HTTP ${response.status}`);
            return response.json();
        }),
        fetch("/map/usage-points").then(response => {
            if (!response.ok) throw new Error(`Usage points: HTTP ${response.status}`);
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

        const connectionLayer = L.geoJSON(null, {
            style: {
                color: "#2563eb",
                weight: 2,
                opacity: 0.8
            },
            onEachFeature: function(feature, layer) {
                const popup = document.createElement("div");
                const title = document.createElement("strong");
                const details = document.createElement("div");

                title.textContent =
                    `${feature.properties.station1} – ${feature.properties.station2}`;

                details.textContent =
                    `${feature.properties.station1_id} – ${feature.properties.station2_id}`;

                popup.append(title, details);
                layer.bindPopup(popup);
            }
        });

        const markers = new Map();
        let selectedStationId = null;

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

        // Find all stations transitively connected to the selected station.
        function connectedStationIds(visibleIds) {
            if (!selectedStationId || !visibleIds.has(selectedStationId)) {
                return new Set();
            }

            const adjacency = new Map();

            connections.features.forEach(feature => {
                const p = feature.properties;
                const station1 = p.station1_id;
                const station2 = p.station2_id;

                if (!visibleIds.has(station1) || !visibleIds.has(station2)) {
                    return;
                }

                if (!adjacency.has(station1)) {
                    adjacency.set(station1, []);
                }

                if (!adjacency.has(station2)) {
                    adjacency.set(station2, []);
                }

                adjacency.get(station1).push(station2);
                adjacency.get(station2).push(station1);
            });

            const connected = new Set([selectedStationId]);
            const queue = [selectedStationId];

            while (queue.length > 0) {
                const current = queue.shift();

                for (const neighbour of adjacency.get(current) || []) {
                    if (connected.has(neighbour)) continue;

                    connected.add(neighbour);
                    queue.push(neighbour);
                }
            }

            return connected;
        }

        function updateConnections(connectedIds) {
            connectionLayer.clearLayers();

            if (!selectedStationId || connectedIds.size <= 1) {
                map.removeLayer(connectionLayer);
                return;
            }

            const selectedConnections = connections.features.filter(feature => {
                const p = feature.properties;

                return (
                    connectedIds.has(p.station1_id) &&
                    connectedIds.has(p.station2_id)
                );
            });

            connectionLayer.addData({
                type: "FeatureCollection",
                features: selectedConnections
            });

            if (selectedConnections.length > 0) {
                connectionLayer.addTo(map);
            } else {
                map.removeLayer(connectionLayer);
            }
        }

        function updateMarkers() {
            markerLayer.clearLayers();

            const visibleIds = visibleStationIds();

            if (selectedStationId && !visibleIds.has(selectedStationId)) {
                selectedStationId = null;
            }

            const connectedIds = connectedStationIds(visibleIds);

            substations.features.forEach(feature => {
                const id = feature.properties.id;

                if (!visibleIds.has(id)) return;

                const marker = markers.get(id);

                if (id === selectedStationId) {
                    marker.setRadius(7);
                } else if (connectedIds.has(id)) {
                    marker.setRadius(6);
                } else {
                    marker.setRadius(5);
                }

                marker.addTo(markerLayer);
            });

            updateConnections(connectedIds);
        }

        // Station markers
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
                selectedStationId = feature.properties.id;
                updateMarkers();
            });

            markers.set(feature.properties.id, marker);
        });

        // Usage point markers
        usagePoints.features.forEach(feature => {
            const coordinates = feature.geometry.coordinates;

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

            name.textContent =
                feature.properties.name || "Overdrachtspunt";

            id.textContent = feature.properties.id;

            popup.append(name, id);
            marker.bindPopup(popup);

            usagePointLayer.addLayer(marker);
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

        map.addControl(new MapFilter());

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
