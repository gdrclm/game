# dialogue-runtime.js

Код — `js/dialogue/dialogue-runtime.js` · загрузка через `index.html`
Раздел — [[dialogue]]

## Точки входа
`dialogueRuntime.getActiveDialogueState`, `dialogueRuntime.startDialogue`, `dialogueRuntime.canStartDialogue`, `dialogueRuntime.clearDialogue`, `dialogueRuntime.chooseChoice`

## Читает
- [[code/js/effects-system|effects-system.js]] · `effects.spawnInventoryUse`
- [[code/js/ui/merchant-ui|ui/merchant-ui.js]] · `merchantUi.openMerchantPanel`
- [[code/js/ui/ui-system|ui/ui-system.js]] · `ui.setActionMessage`

## Где используется
- [[code/js/ui/ui-system|ui/ui-system.js]] · `dialogueRuntime.canStartDialogue`, `dialogueRuntime.startDialogue`
- [[code/js/ui/dialogue-ui|ui/dialogue-ui.js]] · `dialogueRuntime.getActiveDialogueState`
