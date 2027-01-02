# Измерения сквозного Phase 2

[Открытие и чтение](../docs/context/review/phase2-lab/ROOT_RESOURCE_READ.md) · `root_read_cost.py:survey(folder,pin)` отдельно измеряет загрузку, выборку и запись JSON в регионах от 1 до 128 по стороне. Для понимания единиц см. [[phase2_handoff]].

[[phase2_handoff]] · [[phase2]] · [[weather_sources]]
Пути к программам относительно `docs/context/review/phase2-lab/`.
[Текущий шаг](../docs/context/review/phase2-lab/CHECKPOINT.md) · [Пробы G9](../docs/context/review/phase2-lab/PLAN.md)

## Создание

- `run_candidate.py:execute` принимает один корень и пустой путь.
- `--handoff` включает географический допуск и выдачу мест при успехе.
- `root_weather.py:run` выбирает два сечения через `run_air.py:run(paired=True)`.
- `condensable.py:ProfileFlow` передаёт текущие узлы и две упорядоченные границы.
- `root_sections.py:Pair` проверяет геометрию, затем вызывает `root_sections.cpp:cuts`.
- Контроль `root_section_tests.py:actual,quarters` — те же данные, обе формулы.
- [Измерения и бюджет](../docs/context/review/phase2-lab/ROOT_SECTIONS.md).
- `cost.json` содержит стоимость стадий, пик процесса Python и максимум детей отдельно.
- `costEngine.json` измеряет устройство, выдачу и память Phase 2.
- Скорость отдельной формулы не предсказывает время всей генерации.

## Просмотр полей

- `root_snapshots.cjs:open` требует SHA-256 распакованного канона от проверенного запуска.
- `index` возвращает имена полей и точные адреса записей давления или ритма.
- `snapshot` принимает `DOMAIN.FIELD`, полный `TYPE:ID` или `profiles`.
- `fieldSnapshot` передаёт само значение и ряды `sourceTruth` в штатный debug.
- Проверка `root_snapshot_tests.cjs:inspect` использует имена исходных контрактов.
- [Примеры команд](../docs/context/review/phase2-lab/ROOT_SNAPSHOTS.md).
- Не используйте отладочные снимки для допуска, импорта и решений WorldGen.
