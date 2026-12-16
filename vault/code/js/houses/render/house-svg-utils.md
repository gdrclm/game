# house-svg-utils.js

Код — `js/houses/render/house-svg-utils.js` · загрузка через `index.html`
Раздел — [[houses]]

## Точки входа
`houseVisuals.getDiamondPoints`, `houseVisuals.midpoint`, `houseVisuals.lerpPoint`, `houseVisuals.insetDiamond`, `houseVisuals.insetWallQuad`, `houseVisuals.translatePoints`, `houseVisuals.pointsToSvg`, `houseVisuals.createSvgImage`

## Читает
- [[code/js/houses/layout/house-layout-core|houses/layout/house-layout-core.js]] · `houseLayout.projectIsoLocal`
- [[code/js/render/scene-renderer|render/scene-renderer.js]] · `render.render`

## Где используется
- [[code/js/houses/render/house-body-builder|houses/render/house-body-builder.js]] · `houseVisuals.getDiamondPoints`, `houseVisuals.insetDiamond`, `houseVisuals.midpoint` и ещё 1
- [[code/js/houses/render/house-svg-builder|houses/render/house-svg-builder.js]] · `houseVisuals.getDiamondPoints`, `houseVisuals.translatePoints`, `houseVisuals.pointsToSvg` и ещё 1
- [[code/js/houses/render/house-interior-builder|houses/render/house-interior-builder.js]] · `houseVisuals.lerpPoint`, `houseVisuals.getDiamondPoints`, `houseVisuals.insetDiamond`
- [[code/js/houses/render/house-roof-builder|houses/render/house-roof-builder.js]] · `houseVisuals.getDiamondPoints`, `houseVisuals.lerpPoint`
- [[code/js/houses/render/house-variant-cache|houses/render/house-variant-cache.js]] · `houseVisuals.createSvgImage`
