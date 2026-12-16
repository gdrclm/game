# weather-runtime.js

Код — `js/expedition/weather-runtime.js` · загрузка через `index.html`
Раздел — [[expedition]]

## Точки входа
`weatherRuntime.getWeatherLabel`, `weatherRuntime.getWeather`, `weatherRuntime.getWeatherForIsland`, `weatherRuntime.drawCurrentWeatherOverlay`, `weatherRuntime.WEATHER_DEFINITIONS`, `weatherRuntime.getWeatherSummary`

## Читает
- [[code/js/expedition/expedition-shared|expedition/expedition-shared.js]] · `expeditionShared.clamp`, `expeditionShared.createIslandRandom`
- [[code/js/utils|utils.js]] · `utils.createSeededRandom`

## Где используется
- [[code/js/render/scene-renderer|render/scene-renderer.js]] · `weatherRuntime.drawCurrentWeatherOverlay`, `weatherRuntime.getWeatherForIsland`, `weatherRuntime.getWeather`
- [[code/js/expedition/progression|expedition/progression.js]] · `weatherRuntime.getWeather`
- [[code/js/movement|movement.js]] · `weatherRuntime.getWeatherLabel`
- [[code/js/render/debug-renderer|render/debug-renderer.js]] · `weatherRuntime.getWeatherLabel`
- [[code/js/ui/status-ui|ui/status-ui.js]] · `weatherRuntime.getWeatherLabel`
