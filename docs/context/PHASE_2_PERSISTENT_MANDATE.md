# Persistent engineering mandate — Phase 2 completion

## 24 декабря 2026 · AUTHOR — уточнения после промежуточного аудита Atlas-5 (B/B/B/B/B/B)

1. **Физическая достаточность.** Причинно достоверная процедурная модель с обоснованными упрощениями. Документировать область применимости, источники, погрешности и влияние на обязательные контракты. Не стремиться к максимальной точности как самостоятельной цели; не прекращать исследования, необходимые для обязательных критериев.
2. **Архипелаги.** Геологическое семейство (ранее утверждённые механизмы разделения суши и общего подводного основания) и географический архипелаг — отдельные, потенциально пересекающиеся сущности. Географическое объединение не доказывает родство; сохранять идентичность, связи и происхождение отдельно. Не отменять действующие критерии допуска и не вводить квоты.
3. **Стратегия.** Природные фазы определяют физическую доступность и потенциальную стратегическую значимость, а не окончательную историческую, политическую или экономическую роль. Последующие фазы реализуют этот потенциал; сейчас их не разрабатывать. Сохранять обязательные узкие места и действующий порог 0,30.
4. **Погода.** Допускается вероятностное возникновение событий из физически обоснованных условий температуры, влажности, давления, ветра, сезонности и географии, с воспроизводимым seeded источником и независимой проверкой причинной зависимости, частоты, длительности и интенсивности. Различать наблюдение и модельное событие; дождь или конвекция сами по себе не доказывают шторм. Не требовать полной атмосферы E; не заполнять неизвестные обязательные поля неподтверждёнными числами. Сохранить 14 потоков и W.
5. **Ресурсы.** Количество, доступность, качество в пределах модели, возобновляемость и сезонная устойчивость — природные свойства. Достаточность для конкретных обитателей определяется позднее относительно их потребностей. Ненулевой сток не доказывает полезное водообеспечение; не изобретать население, потребление или качество без источника. Сохранять обязательные поля давления и ритма Phase 2.
6. **Приоритет.** Параллельно развивать физический фундамент и восстанавливать полный сквозной pipeline Phase 2: реальные владельцы, обязательные коллекции, строгий вход, давление и ритм, все семейства валидации, экспорт/импорт и автономный региональный/2D handoff. Не ждать завершения всех физических исследований для независимых интеграционных работ. При блокере фиксировать точную зависимость и продолжать независимые задачи. Проверять оригинальные требования Phase 2, включая контраст, восстановление, планирование и gameplay projection, без реализации будущих систем.

Это нормативные авторские уточнения, а не подтверждение результатов Atlas-5, утверждение конкретной калибровки или разрешение на внедрение. Сохраняются предыдущие авторские решения, строгие критерии, исторические версии, запрет Phase 3/main/merge/переключения основной версии и отдельная авторская приёмка. При реальном конфликте обязательных требований запросить решение автора, не ослаблять их самостоятельно. Продолжить текущий Persistent с фактического checkpoint, без перезапуска Atlas-5.


Author directive: continue autonomously from Atlas-4 until engineering readiness for author testing, then address author feedback until explicit Phase 2 acceptance. Atlas-4 is the first internal milestone, not the terminal objective.

Scope: worldgen/v1-foundation-closure only. No main changes, merge, Phase 3, or production version switch without separate authorization. Existing author decisions, validators, causal streams, W, historical controls and acceptance requirements remain binding. Read AGENTS.md, CONTEXT_MAP, vault and current context documents on each resumption.

## Operating loop
Audit actual HEAD and evidence; plan next internal goal; implement; test; visually inspect; analyze; correct; integrate; document; commit; reassess. Resume from the latest verified checkpoint; Atlas-4 was the initial milestone, not a task to restart. Continue independent work when one direction is blocked. Subsequent milestones are selected from actual defects and Phase 2 requirements, not an arbitrary Atlas count. Routine reversible engineering decisions are delegated; conceptual changes, altered mandatory criteria, promotion and acceptance remain author decisions. Queue such questions with evidence and alternatives; stop only dependent work. If no meaningful independent work remains, checkpoint and request the missing decision. No repeated identical failed experiments.

## Integrity and readiness
Preserve causal identity, autonomy, deterministic replay, strict validation, budgets, negative controls, historical four roots and independent predeclared holdouts. No fake scores, weakened gates, seed cherry-picking, artificial geography or unsupported claims. Distinguish suitability from physical generation. WorldGen is independent of representation; verify existing 2D isometric handoff separately. No implementation of future phases or gameplay systems.

Audit all original Phase 2 requirements, not only Atlas-4: pipeline, orchestration, contracts, strict admission, export/import, headless generation, regional/local handoff, F8/F9 and Foundation Closure. Record performance, regression and visual evidence. Keep F8/F9 and Foundation Closure open pending author acceptance.

## Durable checkpoint
Update PROJECT_STATE, NEXT_ENGINEERING_MILESTONE, ACTIVE_CHECKLIST, DESIGN_DECISIONS, AUTHOR_REVIEW_QUEUE and relevant vault cards after substantive cycles. Record HEAD, current milestone, evidence, commands, open defects, blockers, next action and author questions. Resume from actual checkpoint rather than repeating completed work.

## Author gate
Prepare a fixed release candidate SHA, launch instructions, fresh and control seed generation, diagnostic views, 2D handoff checks, expected results, known limitations, comparison with baseline and test scenarios. Set AWAITING_AUTHOR_TESTING only when all mandatory engineering criteria are satisfied and blocking defects are resolved. Do not silently mutate the tested candidate. Await explicit feedback, correct defects, rerun tests and issue a new candidate as necessary. Silence is not acceptance.

Final status PHASE_2_AUTHOR_ACCEPTED requires explicit author acceptance, resolution of blocking feedback, evidence of all mandatory requirements, and recorded closure of F8/F9 and Foundation Closure. Then stop; no Phase 3, merge or production promotion without separate permission.

This mandate governs subsequent internal milestones; Atlas-4 specification remains binding for its own scope. It does not itself activate an external scheduler or agent.

## 31 декабря 2026 · AUTHOR · Final Engineering Mandate и Execution Addendum §§21–28

Завершается существующий объём Phase 2. Основание d57dacc, продолжение с последней проверенной ревизии. Новая работа привязывается к исходному требованию, доказанному дефекту или критерию готовности. Сохраняются B/B/B/B/B/B, все исторические версии и результаты. Основная версия worldgen-v1-causal-streams, единая кандидатная сборка выбирается отдельно. Продуктовые изменения и изменения достаточности требуют решения автора с доказательствами, вариантами A/B/C, последствиями и рекомендацией.

[Шлюзы G1–G10](review/phase2-lab/GATES.md) и [классификация P0–P3](review/phase2-lab/DEFECTS.md) обязательны. До кандидата устраняются все P0 и P1. Порядок приоритета — штатная интеграция, исходные контракты, сквозная причинность, строгий экспорт и повторный импорт, региональная и локальная выдача, практичность, кандидат. Шлюзы дополняют итоговое сопоставление каждой исходной обязанности с реализацией, доказательством, валидацией, статусом, ограничениями и блокерами. Отдельная лабораторная проба не закрывает шлюз.

Протокол испытаний, остановки, восстановления и границы исследований в [рабочем плане](review/phase2-lab/PLAN.md). Хранить проверенный SHA, незавершённые опыты, следующее действие и независимые задачи в [контрольной точке](review/phase2-lab/CHECKPOINT.md). Техническое прерывание не завершает работу. После испытаний доработки выпускаются новой зафиксированной версией. Не создавать отдельный игровой интерфейс. Не переходить к следующей фазе и не объединять ветки.
