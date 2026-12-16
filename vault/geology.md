# geology

Плиты, кора, рельеф, поднятие и независимый уровень воды.

[[00_INDEX]] · [[climate]] · [[islands]]

## Код и ориентиры

- `js/worldgen/macro/continental-cohesion-analyzer.js` · getContinentalCohesionOutputContract / analyzeContinentalCohesion
- `js/worldgen/macro/continental-crust.js` · evaluateContinentalCrust / validateContinentalCrust
- `js/worldgen/macro/continental-shoreline.js` · inspectLevel / resolveSupportedChain
- `js/worldgen/macro/crust-relief-response.js` · describeCrustReliefResponse / validateCrustReliefResponse
- `js/worldgen/macro/final-terrain.js` · oceanForm / buildFinalTerrain
- `js/worldgen/macro/finite-contact.js` · finiteContactWeight / primitive
- `js/worldgen/macro/hotspot-drift-trace.js` · bendHotspotTrack
- `js/worldgen/macro/independent-water-datum.js` · visit / buildIndependentShoreline
- `js/worldgen/macro/offshore-elevation.js` · raiseOffshoreHotspotChain / depositInheritedHotspotChain
- `js/worldgen/macro/relief-elevation-generator.js` · generateReliefElevation / getReliefElevationGeneratorDescriptor
- `js/worldgen/macro/tectonic-skeleton-generator.js` · generateContactDeformationTectonicSkeleton / getTectonicSkeletonGeneratorDescriptor
