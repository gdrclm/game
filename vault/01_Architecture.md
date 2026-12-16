# 01 Architecture

Запуск браузерной игры, конфигурация и общие реестры. Порядок загрузки задаёт index.html. Архитектурные границы описаны в ARCHITECTURE.md.

[[00_INDEX]] · [[state]] · [[ui_controls]]

## Код и ориентиры

- [[code/js/config|config.js]] · `js/config.js` · canvas / ctx
- [[code/js/content-registry|content-registry.js]] · `js/content-registry.js` · getTravelZoneLabel / drawTileAtContext
- [[code/js/init|init.js]] · `js/init.js` · showErrorToUser / initializeGame
- [[code/js/pwa|pwa.js]] · `js/pwa.js` · scheduleServiceWorkerRegistration / initializePwa
- [[code/js/utils|utils.js]] · `js/utils.js` · nextRandom / generateWorldSeed
