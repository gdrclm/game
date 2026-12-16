# islands

Региональная поверхность, острова, водные компоненты и среда.

[[00_INDEX]] · [[climate]] · [[transport]]

## Код и ориентиры

- `js/worldgen/macro/archipelago-significance-generator.js` · getArchipelagoSignificanceOutputContract / generateArchipelagoSignificance
- `js/worldgen/macro/regional-archipelago-islands.js` · extractRegionalArchipelagoIslands / validateRegionalIslandSurface
- `js/worldgen/macro/regional-archipelago-surface.js` · buildVentRaster / buildRegionalArchipelagoSurface
- `js/worldgen/macro/regional-archipelago-water.js` · measureRegionalCarrierCapacity / measureRegionalIslandEligibility
- `js/worldgen/macro/regional-archipelago.js` · bindRegionalArchipelago / validateRegionalArchipelago
- `js/worldgen/macro/regional-island-environment.js` · countIslandSeaLinks / validateRegionalIslandEnvironment
- `js/worldgen/macro/regional-island-terrain.js` · measureIslandPhysicalSetting / validateIslandPhysicalSetting
- `js/worldgen/macro/regional-water-projection.js` · crossesWater / allowsRegionalWaterStep
