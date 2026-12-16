# merchant-ui.js

Код — `js/ui/merchant-ui.js` · загрузка через `index.html`
Раздел — [[ui_controls]]

## Точки входа
`merchantUi.openMerchantPanel`, `merchantUi.persistMerchantState`, `merchantUi.closeMerchantPanel`, `merchantUi.getOpenMerchantSource`, `merchantUi.escapeHtml`, `merchantUi.formatQuantityLabel`, `merchantUi.getMerchantInspectableItems`, `merchantUi.getMerchantDescriptionState`, `merchantUi.renderMerchantPanel`, `merchantUi.handleMerchantPanelClick`

## Читает
- [[code/js/ui/ui-system|ui/ui-system.js]] · `uiBridge.getUi`, `uiBridge.getHouseEncounter`, `uiBridge.getElements` и ещё 5
- [[code/js/effects-system|effects-system.js]] · `effects.spawnInventoryUse`

## Где используется
- [[code/js/dialogue/dialogue-runtime|dialogue/dialogue-runtime.js]] · `merchantUi.openMerchantPanel`
