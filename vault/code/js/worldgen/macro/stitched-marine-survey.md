# stitched-marine-survey.js

Код — `js/worldgen/macro/stitched-marine-survey.js` · загрузка через `index.html`
Раздел — [[transport]]

## Точки входа
- `surveyStitchedMarineGeometry(geography, surface, weather)` — проверяет геометрию маршрутов на объединённой сетке и возвращает weatherByRoute и контрольные суммы привязки к поверхности.
- `validateStitchedMarineGeometry(geography)` — проверяет сохранённые маршруты и измерения. Возвращает массив ошибок.

`worldgenMacro.surveyStitchedMarineGeometry`, `worldgenMacro.validateStitchedMarineGeometry`

## Читает
- [[code/js/worldgen/macro/regional-archipelago-surface|worldgen/macro/regional-archipelago-surface.js]] · `worldgenMacro.decodeRegionalElevation`
- [[code/js/worldgen/macro/stitched-water-grid|worldgen/macro/stitched-water-grid.js]] · `worldgenMacro.createStitchedWaterGrid`

## Где используется
- [[code/js/worldgen/macro/macro-geography-package-builder|worldgen/macro/macro-geography-package-builder.js]] · `worldgenMacro.surveyStitchedMarineGeometry`
- [[code/js/worldgen/macro/marine-route-geometry|worldgen/macro/marine-route-geometry.js]] · `worldgenMacro.validateStitchedMarineGeometry`
