# Повтор ограниченного опыта

[Отчёт](../../FOUNDATION_PHASE_0_CAUSAL_STREAMS.md) · [План до расчётов](PLAN.md) · [Реестр](CONSUMERS.md)

Из корня репозитория в Bash, Node 22.23.5. Внешние зависимости не нужны. Команды читают эталоны, результат для проверки создают в отдельном каталоге. Процессы независимы. Внутренние наблюдатели подключены только к частным экземплярам загрузчика.

```bash
set -euo pipefail
D=docs/context/review/causal-streams
out=$(mktemp -d)
node "$D/../tone-isolation/run.cjs" --check
node "$D/../tone-isolation/checkpoint.cjs" | cmp - "$D/../tone-isolation/checkpoint.json"
node "$D/../canon-propagation/check.cjs" --check
node tests/worldgen-v1-selection.cjs
for name in baseline history; do
  node "$D/$name.cjs" | cmp - "$D/$name.jsonl"
done
for name in addresses description consumption compatibility; do
  node "$D/$name.cjs" | cmp - "$D/$name.json"
done
for seed in 2027808484 1168653571 42 3224355349; do
  node "$D/probe.cjs" "$seed" > "$out/$seed.jsonl"
done
cat "$out"/{2027808484,1168653571,42,3224355349}.jsonl | cmp - "$D/interventions.jsonl"
node "$D/verify.cjs"
```

Эталоны baseline и history получены независимо до сравнения с рабочей версией. Для проверки базы при наличии объекта git выполнить в том же окружении

```bash
mkdir "$out/base"
git archive b4dcda4026bfe2b53c6c3ade870a0f7069614758 js/worldgen index.html | tar -x -C "$out/base"
for name in baseline history; do
  node "$D/$name.cjs" "$out/base" | cmp - "$D/$name.jsonl"
done
```

## Что измерено

- [baseline](baseline.jsonl) — все адреса и SHA-256 замороженного вывода Phase 0. strict — SHA-256 строгой оболочки без admission, либо false, тогда записаны фаза, доказательство отказа и его хеш. phase1 включает handoff. [history](history.jsonl) — отдельная реальная первая попытка C3 для каждого из четырёх корней, включая физические поля и хеш checkpoint без world. Отмена после первой попытки, принятие имеет приоритет. Исторический контрольный пример lab хранится [отдельно](../tone-isolation/checkpoint.json).
- [addresses](addresses.json) — независимая проверка BigInt для ASCII, четыре профиля, обычные адреса и все 14 шагов разрешения коллизий. [description](description.json) — реальные вызовы Phase 1. alias введён на входе потребителя как отрицательный лабораторный пример, в валидный экспорт не попадал.
- [interventions](interventions.jsonl) — 32 расчёта, включая два полных возврата. В каждой строке historical и streams содержат все 14 адресов. profile — хеш пакета Phase 0. draws включает прямые nextFloat от createMacroRng с фактическим номером и локальным адресом. Наблюдатель не перехватывает выборки внутри замыканий nextInt, отдельные хешированные или региональные генераторы. Поэтому первая запись может иметь индекс 8. water содержит самостоятельную выборку владельца воды. signed — высоты после морской обработки, regional — растр или null при отсутствии, weather — массив измерений вдоль путей. intake — контроль чтения на границе Phase 2, отсутствует при отказе Phase 1. Эталон истории старой C3 получен с отдельным наблюдателем. Все хеши от JSON.stringify в порядке производителя.
- [consumption](consumption.json) — фактические вызовы RNG профиля и все классы различий при замене одного бита на входе Phase 2. Для отклонённого мира сравниваются диагностические пакеты, сводки и отчёт, для принятого — весь экспорт. [compatibility](compatibility.json) — сверка версий, импорта, возврата, отрицательных проб и продолжения. В profileDraws каждая серия из 238 значений включает 14 синтезов по 17 выборок. Отдельно проверяется полный профиль и все 13 числовых вмешательств в probe.
- [verify.cjs](verify.cjs) даёт быструю смысловую проверку сохранённых строк. Для проверки новой сборки нужно также пересчитать файлы командами выше.
