# houses

Внутреннее устройство домов, планировка и отрисовка.

[[00_INDEX]] · [[interactions]] · [[render]]

## Код и ориентиры

- [[code/js/houses/house-runtime|houses/house-runtime.js]] · `js/houses/house-runtime.js` · isTileBlockedByHouse / canTraverseBetweenTiles
- [[code/js/houses/layout/house-footprints|houses/layout/house-footprints.js]] · `js/houses/layout/house-footprints.js` · createLShapeCells / createHouseFootprint
- [[code/js/houses/layout/house-layout-core|houses/layout/house-layout-core.js]] · `js/houses/layout/house-layout-core.js` · expandCells / projectIsoLocal
- [[code/js/houses/layout/house-layout-metadata|houses/layout/house-layout-metadata.js]] · `js/houses/layout/house-layout-metadata.js` · buildFootprintLayout / getFootprintLayout
- [[code/js/houses/layout/house-placement|houses/layout/house-placement.js]] · `js/houses/layout/house-placement.js` · createChunkHouses / doesShapeTouchHouse
- [[code/js/houses/render/house-body-builder|houses/render/house-body-builder.js]] · `js/houses/render/house-body-builder.js` · buildBodyGeometry
- [[code/js/houses/render/house-drawer|houses/render/house-drawer.js]] · `js/houses/render/house-drawer.js` · drawExteriorHouseSouthParts / drawExteriorHouseNorthParts
- [[code/js/houses/render/house-interior-builder|houses/render/house-interior-builder.js]] · `js/houses/render/house-interior-builder.js` · createWallQuad / buildInteriorGeometry
- [[code/js/houses/render/house-palettes|houses/render/house-palettes.js]] · `js/houses/render/house-palettes.js` · houseVisuals / palettes
- [[code/js/houses/render/house-roof-builder|houses/render/house-roof-builder.js]] · `js/houses/render/house-roof-builder.js` · buildChimneyGeometry / buildRoofGeometry
- [[code/js/houses/render/house-svg-builder|houses/render/house-svg-builder.js]] · `js/houses/render/house-svg-builder.js` · renderWindows / createHouseSvgVariant
- [[code/js/houses/render/house-svg-utils|houses/render/house-svg-utils.js]] · `js/houses/render/house-svg-utils.js` · pointsToSvg / createSvgImage
- [[code/js/houses/render/house-variant-cache|houses/render/house-variant-cache.js]] · `js/houses/render/house-variant-cache.js` · getHouseVariant
