# house-layout-core.js

Код — `js/houses/layout/house-layout-core.js` · загрузка через `index.html`
Раздел — [[houses]]

## Точки входа
`houseLayout.tileKey`, `houseLayout.projectIsoLocal`, `houseLayout.randomInt`, `houseLayout.expandCells`, `houseLayoutInternals.createUniqueCells`, `houseLayoutInternals.createRectangleCells`, `houseLayoutInternals.normalizeCells`, `houseLayoutInternals.getCellBounds`

## Читает
Прямых ссылок на другие файлы в карте нет.

## Где используется
- [[code/js/houses/layout/house-placement|houses/layout/house-placement.js]] · `houseLayout.tileKey`, `houseLayout.expandCells`, `houseLayout.projectIsoLocal` и ещё 1
- [[code/js/houses/layout/house-footprints|houses/layout/house-footprints.js]] · `houseLayout.tileKey`, `houseLayout.randomInt`
- [[code/js/houses/house-runtime|houses/house-runtime.js]] · `houseLayout.tileKey`
- [[code/js/houses/layout/house-layout-metadata|houses/layout/house-layout-metadata.js]] · `houseLayout.tileKey`
- [[code/js/houses/render/house-body-builder|houses/render/house-body-builder.js]] · `houseLayout.tileKey`
- [[code/js/houses/render/house-interior-builder|houses/render/house-interior-builder.js]] · `houseLayout.tileKey`
- [[code/js/houses/render/house-roof-builder|houses/render/house-roof-builder.js]] · `houseLayout.projectIsoLocal`
- [[code/js/houses/render/house-svg-utils|houses/render/house-svg-utils.js]] · `houseLayout.projectIsoLocal`
- [[code/js/interactions/world-spawn-runtime|interactions/world-spawn-runtime.js]] · `houseLayout.tileKey`
