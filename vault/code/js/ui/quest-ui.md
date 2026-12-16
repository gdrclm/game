# quest-ui.js

Код — `js/ui/quest-ui.js` · загрузка через `index.html`
Раздел — [[ui_controls]]

## Точки входа
`questUi.syncQuestState`, `questUi.renderQuestTracker`, `questUi.toggleQuestPanel`, `questUi.toggleQuestEntry`

## Читает
- [[code/js/economy/courier-runtime|economy/courier-runtime.js]] · `courierRuntime.getCurrentTimeAdvanceCount`, `courierRuntime.formatCourierEtaFromRemainingAdvances`
- [[code/js/ui/ui-system|ui/ui-system.js]] · `uiBridge.renderAfterStateChange`, `uiBridge.getItemDefinition`

## Где используется
- [[code/js/ui/mobile-ui|ui/mobile-ui.js]] · `questUi.syncQuestState`
