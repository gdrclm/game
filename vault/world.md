# world

Хранение чанков и запросы к клеткам текущей игры.

[[00_INDEX]] · [[map]] · [[physics]]

Atlas-4 в `docs/context/review/atlas4/`. Проверка getChunk без запуска generateChunk — `view4.cjs`. Обмен ссылками на гранях — `patches4.cjs`. Ограничения в HANDOFF.md.

## Код и ориентиры

- [[code/js/world-system|world-system.js]] · `js/world-system.js` · world
- [[code/js/world/chunk-store|world/chunk-store.js]] · `js/world/chunk-store.js` · storeChunk / unloadChunk
- [[code/js/world/tile-query|world/tile-query.js]] · `js/world/tile-query.js` · getTileInfo / updatePlayerContext
