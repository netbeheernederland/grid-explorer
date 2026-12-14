# Grid Explorer

Grid Explorer is een generiek demonstratie- en exploratieplatform voor het
elektriciteitsnet gebaseerd op NBNL-informatiemodellen en RDF/SPARQL-bronnen.

## Starting

Navigate to the `docker/` directory and start the `compose.yml`:

## Populating `data/`

[source,bash]
----
oxigraph-import --threads 2 --memory-mb 2048 --batch-size 100000 data/ equipment.jsonld
----
