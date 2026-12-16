# save-load.js

Код — `js/state/save-load.js` · загрузка через `index.html`
Раздел — [[state]]

## Точки входа
- `buildSaveSnapshot(state = window.Game.state)` — возвращает версионированный снимок состояния по доменам. Поля доменов и версия находятся в [[code/js/state/game-state-schema|game-state-schema.js]].
- `loadFromSlot(slotId)` — возвращает копию записи слота со snapshot и metadata либо null. Для преобразования старых снимков см. hydrateStateFromSnapshot(snapshot) в этом файле.

`saveLoad.applySnapshotToState`, `saveLoad.buildSaveSnapshot`, `saveLoad.clearStorage`, `saveLoad.loadFromSlot`, `saveLoad.resetRuntimeState`, `saveLoad.SAVE_SLOT_COUNT`, `saveLoad.SAVE_SLOT_PREFIX`, `saveLoad.STORAGE_KEY`, `saveLoad.buildSaveSlotMetadata`, `saveLoad.hydrateStateFromSnapshot` и ещё 18

## Читает
- [[code/js/state/game-state-schema|state/game-state-schema.js]] · `stateSchema.cloneValue`, `stateSchema.createDomainState`, `stateSchema.splitStateByDomain` и ещё 4

## Где используется
- [[code/js/init|init.js]] · `saveLoad.applySnapshotToState`, `saveLoad.resetRuntimeState`, `saveLoad.clearStorage` и ещё 1
- [[code/js/perf/runtime-profiler|perf/runtime-profiler.js]] · `saveLoad.buildSaveSnapshot`

Неоднозначные имена — `ui.lastActionMessage`.
