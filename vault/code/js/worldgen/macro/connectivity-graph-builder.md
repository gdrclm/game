# connectivity-graph-builder.js

Код — `js/worldgen/macro/connectivity-graph-builder.js` · загрузка через `index.html`
Раздел — [[transport]]

## Точки входа
`worldgenMacro.resolvePhysicalCoastalTopology`, `worldgenMacro.getConnectivityGraphBuilderDescriptor`, `worldgenMacro.getConnectivityGraphInputContract`, `worldgenMacro.getConnectivityGraphOutputContract`, `worldgenMacro.describeConnectivityGraphDependencyAvailability`, `worldgenMacro.selectMajorRouteEndpoints`, `worldgenMacro.buildConnectivityGraph`

## Читает
- [[code/js/worldgen/macro/marine-route-geometry|worldgen/macro/marine-route-geometry.js]] · `worldgenMacro.measureChangedLanes`, `worldgenMacro.collectCorridorOutage`, `worldgenMacro.buildMarineAccessEdges` и ещё 2
- [[code/js/worldgen/macro/shared|worldgen/macro/shared.js]] · `worldgenMacro.phaseVersion`, `worldgenMacro.registerModule`, `worldgenMacro.registerPipelineStep`
- [[code/js/worldgen/macro/coastal-access-topology|worldgen/macro/coastal-access-topology.js]] · `worldgenMacro.buildCoastalAccessTopology`
- [[code/js/worldgen/macro/stitched-water-grid|worldgen/macro/stitched-water-grid.js]] · `worldgenMacro.createStitchedWaterGrid`

## Где используется
- [[code/js/worldgen/macro/macro-geography-generator|worldgen/macro/macro-geography-generator.js]] · `worldgenMacro.resolvePhysicalCoastalTopology`
- [[code/js/worldgen/macro/regional-archipelago|worldgen/macro/regional-archipelago.js]] · `worldgenMacro.resolvePhysicalCoastalTopology`
