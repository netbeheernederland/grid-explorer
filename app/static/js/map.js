let map = null;

function initializeMap() {

    const element = document.getElementById("map");

    if (!element) {
        return;
    }

    if (map) {
        map.remove();
        map = null;
    }

    map = L.map("map").setView(
        [52.1, 5.2],
        8
    );

    L.tileLayer(
        "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
        {
            maxZoom: 19,
            attribution: "&copy; OpenStreetMap contributors"
        }
    ).addTo(map);

    fetch("/map/substations")
        .then(response => {
            if (!response.ok) {
                throw new Error(`HTTP ${response.status}`);
            }
            return response.json();
        })
        .then(data => {

            if (!element.isConnected) return;

            const markers = L.geoJSON(data, {

                onEachFeature: function(feature, layer) {

                    const popup = document.createElement("div");
                    const name = document.createElement("strong");
                    const id = document.createElement("div");

                    name.textContent = feature.properties.name;
                    id.textContent = feature.properties.id;

                    popup.append(name, id);
                    layer.bindPopup(popup);
                }

            }).addTo(map);

            if (data.features.length > 0) {
                map.fitBounds(markers.getBounds());
            }

            document.getElementById("map-status").textContent =
                `${data.features.length} substations found`;

        })
        .catch(error => {
            if (element.isConnected) {
                document.getElementById("map-status").textContent =
                    `Error loading substations: ${error.message}`;
            }
        });

    setTimeout(() => {
        if (element.isConnected) map.invalidateSize();
    }, 100);
}


document.addEventListener("DOMContentLoaded", initializeMap);

document.addEventListener("htmx:afterSwap", function(event) {

    if (event.detail.target.id === "content") {
        initializeMap();
    }

});
