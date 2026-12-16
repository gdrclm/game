# transport

Измеренные маршруты, проходы, доступность побережья и стратегические связи.

[[00_INDEX]] · [[islands]] · [[macro]]

## Код и ориентиры

- `js/worldgen/macro/chokepoint-analyzer.js` · getChokepointOutputContract / analyzeChokepoints
- `js/worldgen/macro/coastal-access-topology.js` · findApproachShorelines / buildCoastalAccessTopology
- `js/worldgen/macro/coastal-opportunity-analyzer.js` · buildCoastalOpportunityAnalysisPlan / analyzeCoastalOpportunity
- `js/worldgen/macro/connectivity-graph-builder.js` · resolvePhysicalCoastalTopology / buildConnectivityGraph
- `js/worldgen/macro/flow-route-analyzer.js` · analyzeFlowRoutes
- `js/worldgen/macro/isolation-periphery-analyzer.js` · getIsolationPeripheryOutputContract / analyzeIsolationPeriphery
- `js/worldgen/macro/marine-passage-geometry.js` · buildIslandPassageSections / buildCoastalInletSections
- `js/worldgen/macro/marine-route-geometry.js` · validateMarineRouteGeometry / validLeg
- `js/worldgen/macro/regional-passage-geometry.js` · firstBank / survey
- `js/worldgen/macro/stitched-marine-survey.js` · measure / surveyStitchedMarineGeometry
- `js/worldgen/macro/stitched-water-grid.js` · trace / readPath
- `js/worldgen/macro/strategic-region-synthesizer.js` · getStrategicRegionOutputContract / synthesizeStrategicRegions
