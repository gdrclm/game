# transport

[Окна в сводках](../docs/context/review/phase2-lab/REENTRY.md) · `joined_axes.cjs:navigation` — сравнение прямого пути и альтернатив.. [Точное время](../docs/context/review/phase2-lab/NAVIGATION.md) · `navigation_clock.cjs:observed` → `navigation_owner.cjs:prepare`.
[Прямые связи](../docs/context/review/phase2-lab/STRATEGY.md) · `docs/context/review/phase2-lab/strategy_binding.cjs:load(out,i)` → `g`, `proof` и `x.p`. Носители и цены в `strategy_context.cjs`, связи в `strategy_links.cjs`, отбор через `strategy_owner.cjs:run`, вмешательства в `strategy_checks.cjs`. 13 коллекций → [[phase2]].

[Граница материка](../docs/context/review/phase2-lab/MAINLAND_SUPPORT.md) · `docs/context/review/phase2-lab/strategy_support.cjs:load(out,i)` возвращает все сухие секторы в `continental` и исходные зоны `islandSource`. `axis_endpoints.cjs:boundary` различает преграды и море, `edge_binding.cjs:project` перепроверяет выбор и пересчитывает зависимые записи. `archivedCores` только для воспроизведения старого опыта. → [[phase2]]

[Значимость](../docs/context/review/phase2-lab/ARCHIPELAGO.md) · `docs/context/review/phase2-lab/archipelago_checks.cjs:load` → `archipelago_owner.cjs:evaluate`, `archipelago_links.cjs:collect`, `archipelago_window.cjs:service`. 12 коллекций до присоединения стратегии. [[phase2]]

[Сообщение архипелагов](../docs/context/review/phase2-lab/ISLAND_LINES.md) · `docs/context/review/phase2-lab/island_lines.py:problem,pair` → `island_access.cjs:summarize` → `island_checks.cjs:load`. `communication.groups` содержит парные часы, цены и длительность без пересадки.

[Вода по месту](../docs/context/review/phase2-lab/SITE_RESOURCE.md) · `docs/context/review/phase2-lab/site_resource.py:make` → `site_binding.cjs:bind` → `site_clock.cjs:measure` → `site_profile.cjs:at` → `site_checks.cjs:load(out,i)` возвращает `site`, `waterSites`, `siteReceipt`. Участки без высадки сохраняются в теле.

[План измерения ресурса](../docs/context/review/phase2-lab/SITE_PLAN.md) · `docs/context/review/phase2-lab/route_state.py:load` → `water_support.py:contact` → `route_origins.py:interiors`. Длительность и количество сохранять отдельно.

[Изоляция и доступность](../docs/context/review/phase2-lab/ISOLATION.md) · `docs/context/review/phase2-lab/` → `supply_search.py:cover`, `supply_binding.cjs:validate`, `isolation_access.cjs:walk`, `isolation_owner.cjs:project`, `isolation_checks.cjs:load`. Проверка доступа и обмена в `isolation_probes.cjs`. [[phase2]]

[Десятая коллекция](../docs/context/review/phase2-lab/ROUTE_WINDOWS.md) · `docs/context/review/phase2-lab/approach_loss.py`, `route_cells.py` → `route_metric.cjs:trace` → `route_output.cjs:build` → `route_survey.cjs:project` → `route_guard.cjs:load`. `riverBasinIds` отделены от `through`. Формат 3 только с физическим эталоном. [[phase2]]

`docs/context/review/phase2-lab/DETOURS.md` · `cut_clock.py`, `cut_routes.py`, `cut_verify.py`, `cut_owner.cjs:project`, `cut_records.cjs:load`. Различать потерю пристани и полный обход, сверять SHA и `cut-*.json`. Полезность до ролей предварительная.

[Сеть и календарь](../docs/context/review/phase2-lab/ALL_SHORES.md) · `docs/context/review/phase2-lab/route_state.py:load` → `axis_reach.py:reach,frontier` → `route_origins.py:describe` → `axis_endpoints.cjs:targets` → `axis_price.cjs:price` → `axis_routes.py:setup,previous`. Поиск `axis_search.py:CalendarSearch.solve`. Весь граф доступен для замены портов. 4 мира, 180 линий. [[phase2]] [[weather_sources]]

[Карты 10–12](../docs/context/review/atlas5/atlas.pdf) · `atlas5.py:View.witness` восстанавливает адреса обоих путей. `join5.py:load` различает обходы, новые берега и физическую недостижимость.

[Atlas-5](../docs/context/review/atlas5/HOURS.md) · `docs/context/review/atlas5/network5.py:run` строит две выборки на полной карте. `sailing5.py:sample` проверяет одновременность. `witness5.py:recover` и `certify_links5.py:verify` восстанавливают и проверяют линии. Источник времени в [[water_cycle]].

[Сводка](../docs/context/FOUNDATION_ATLAS_4.md) · условная сеть с. 9, 13 [атласа](../docs/context/review/atlas4/atlas.pdf). Данные связей в `docs/context/review/atlas4/evidence/extent.json` и по каждому корню в `*-route-proof.json`.

Измеренные маршруты, проходы, доступность побережья и стратегические связи.

[[00_INDEX]] · [[islands]] · [[macro]]

Atlas-4 в `docs/context/review/atlas4/`. Полная сеть и высадки — `tiles.py` (surface, coverage). Разрезы — `sills.py` (inspect, partition). Стратегический опыт — `routes4.py` (graph, survey), `network.cjs`. Обратная проверка — `check_routes.py`. Область и ограничения — NETWORK.md и CHECKPOINT.md §4. Сезонная погода пока без игровой цены.

## Код и ориентиры

- [[code/js/worldgen/macro/chokepoint-analyzer|worldgen/macro/chokepoint-analyzer.js]] · `js/worldgen/macro/chokepoint-analyzer.js` · getChokepointOutputContract / analyzeChokepoints
- [[code/js/worldgen/macro/coastal-access-topology|worldgen/macro/coastal-access-topology.js]] · `js/worldgen/macro/coastal-access-topology.js` · findApproachShorelines / buildCoastalAccessTopology
- [[code/js/worldgen/macro/coastal-opportunity-analyzer|worldgen/macro/coastal-opportunity-analyzer.js]] · `js/worldgen/macro/coastal-opportunity-analyzer.js` · buildCoastalOpportunityAnalysisPlan / analyzeCoastalOpportunity
- [[code/js/worldgen/macro/connectivity-graph-builder|worldgen/macro/connectivity-graph-builder.js]] · `js/worldgen/macro/connectivity-graph-builder.js` · resolvePhysicalCoastalTopology / buildConnectivityGraph
- [[code/js/worldgen/macro/flow-route-analyzer|worldgen/macro/flow-route-analyzer.js]] · `js/worldgen/macro/flow-route-analyzer.js` · analyzeFlowRoutes
- [[code/js/worldgen/macro/isolation-periphery-analyzer|worldgen/macro/isolation-periphery-analyzer.js]] · `js/worldgen/macro/isolation-periphery-analyzer.js` · getIsolationPeripheryOutputContract / analyzeIsolationPeriphery
- [[code/js/worldgen/macro/marine-passage-geometry|worldgen/macro/marine-passage-geometry.js]] · `js/worldgen/macro/marine-passage-geometry.js` · buildIslandPassageSections / buildCoastalInletSections
- [[code/js/worldgen/macro/marine-route-geometry|worldgen/macro/marine-route-geometry.js]] · `js/worldgen/macro/marine-route-geometry.js` · validateMarineRouteGeometry / validLeg
- [[code/js/worldgen/macro/regional-passage-geometry|worldgen/macro/regional-passage-geometry.js]] · `js/worldgen/macro/regional-passage-geometry.js` · firstBank / survey
- [[code/js/worldgen/macro/stitched-marine-survey|worldgen/macro/stitched-marine-survey.js]] · `js/worldgen/macro/stitched-marine-survey.js` · measure / surveyStitchedMarineGeometry
- [[code/js/worldgen/macro/stitched-water-grid|worldgen/macro/stitched-water-grid.js]] · `js/worldgen/macro/stitched-water-grid.js` · trace / readPath
- [[code/js/worldgen/macro/strategic-region-synthesizer|worldgen/macro/strategic-region-synthesizer.js]] · `js/worldgen/macro/strategic-region-synthesizer.js` · getStrategicRegionOutputContract / synthesizeStrategicRegions
