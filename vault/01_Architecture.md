# 01 Architecture

Запуск браузерной игры, конфигурация и общие реестры. Порядок загрузки задаёт index.html. Архитектурные границы описаны в ARCHITECTURE.md.

[[00_INDEX]] · [[state]] · [[ui_controls]]

## Код и ориентиры

- `js/config.js` · canvas / ctx
- `js/content-registry.js` · getTravelZoneLabel / drawTileAtContext
- `js/init.js` · showErrorToUser / initializeGame
- `js/pwa.js` · scheduleServiceWorkerRegistration / initializePwa
- `js/utils.js` · nextRandom / generateWorldSeed
