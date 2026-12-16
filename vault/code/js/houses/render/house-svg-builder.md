# house-svg-builder.js

Код — `js/houses/render/house-svg-builder.js` · загрузка через `index.html`
Раздел — [[houses]]

## Точки входа
`houseVisuals.createHouseSvgVariant`

## Читает
- [[code/js/houses/render/house-svg-utils|houses/render/house-svg-utils.js]] · `houseVisuals.getDiamondPoints`, `houseVisuals.translatePoints`, `houseVisuals.pointsToSvg` и ещё 1
- [[code/js/houses/layout/house-layout-metadata|houses/layout/house-layout-metadata.js]] · `houseLayout.getFootprintLayout`
- [[code/js/houses/render/house-body-builder|houses/render/house-body-builder.js]] · `houseVisuals.buildBodyGeometry`
- [[code/js/houses/render/house-interior-builder|houses/render/house-interior-builder.js]] · `houseVisuals.buildInteriorGeometry`
- [[code/js/houses/render/house-palettes|houses/render/house-palettes.js]] · `houseVisuals.getPalette`
- [[code/js/houses/render/house-roof-builder|houses/render/house-roof-builder.js]] · `houseVisuals.buildRoofGeometry`

## Где используется
- [[code/js/houses/render/house-variant-cache|houses/render/house-variant-cache.js]] · `houseVisuals.createHouseSvgVariant`
