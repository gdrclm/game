# continental-crust.js

Код — `js/worldgen/macro/continental-crust.js` · загрузка через `index.html`
Раздел — [[geology]]

## Точки входа
`worldgenMacro.publishContinentalCrust`, `worldgenMacro.buildContinentalCrust`, `worldgenMacro.sampleContinentalCrust`, `worldgenMacro.validateContinentalCrust`, `worldgenMacro.measureContinentalBodies`, `worldgenMacro.evaluateContinentalCrust`

## Читает
- [[code/js/worldgen/macro/continental-shoreline|worldgen/macro/continental-shoreline.js]] · `worldgenMacro.getContinentMinimumSize`
- [[code/js/worldgen/macro/crust-relief-response|worldgen/macro/crust-relief-response.js]] · `worldgenMacro.validateCrustReliefResponse`
- [[code/js/worldgen/macro/relief-elevation-generator|worldgen/macro/relief-elevation-generator.js]] · `worldgenMacro.collectLandWaterComponents`

## Где используется
- [[code/js/worldgen/foundation/admission|worldgen/foundation/admission.js]] · `worldgenMacro.publishContinentalCrust`
- [[code/js/worldgen/macro/contracts|worldgen/macro/contracts.js]] · `worldgenMacro.validateContinentalCrust`
- [[code/js/worldgen/macro/crust-relief-response|worldgen/macro/crust-relief-response.js]] · `worldgenMacro.sampleContinentalCrust`
- [[code/js/worldgen/macro/macro-geography-generator|worldgen/macro/macro-geography-generator.js]] · `worldgenMacro.buildContinentalCrust`
- [[code/js/worldgen/macro/macro-geography-package-builder|worldgen/macro/macro-geography-package-builder.js]] · `worldgenMacro.publishContinentalCrust`
