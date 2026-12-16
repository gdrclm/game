# quest-runtime.js

Код — `js/quests/quest-runtime.js` · загрузка через `index.html`
Раздел — [[quests]]

## Точки входа
`questRuntime.getEncounterQuest`, `questRuntime.getActiveQuests`, `questRuntime.ensureQuestCollections`, `questRuntime.buildQuestId`, `questRuntime.syncQuestState`, `questRuntime.getQuestStateById`, `questRuntime.setQuestStateById`, `questRuntime.acceptQuest`, `questRuntime.getQuestProgress`, `questRuntime.advanceQuest` и ещё 3

## Читает
Прямых ссылок на другие файлы в карте нет.

## Где используется
- [[code/js/dialogue/dialogue-registry|dialogue/dialogue-registry.js]] · `questRuntime.getEncounterQuest`
- [[code/js/ui/mobile-ui|ui/mobile-ui.js]] · `questRuntime.getActiveQuests`
