# houses

Внутреннее устройство домов, планировка и отрисовка.

[[00_INDEX]] · [[interactions]] · [[render]]

## Код и ориентиры

- `js/houses/house-runtime.js` · isTileBlockedByHouse / canTraverseBetweenTiles
- `js/houses/layout/house-footprints.js` · createLShapeCells / createHouseFootprint
- `js/houses/layout/house-layout-core.js` · expandCells / projectIsoLocal
- `js/houses/layout/house-layout-metadata.js` · buildFootprintLayout / getFootprintLayout
- `js/houses/layout/house-placement.js` · createChunkHouses / doesShapeTouchHouse
- `js/houses/render/house-body-builder.js` · buildBodyGeometry
- `js/houses/render/house-drawer.js` · drawExteriorHouseSouthParts / drawExteriorHouseNorthParts
- `js/houses/render/house-interior-builder.js` · createWallQuad / buildInteriorGeometry
- `js/houses/render/house-palettes.js` · houseVisuals / palettes
- `js/houses/render/house-roof-builder.js` · buildChimneyGeometry / buildRoofGeometry
- `js/houses/render/house-svg-builder.js` · renderWindows / createHouseSvgVariant
- `js/houses/render/house-svg-utils.js` · pointsToSvg / createSvgImage
- `js/houses/render/house-variant-cache.js` · getHouseVariant
