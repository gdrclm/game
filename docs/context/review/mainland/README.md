# Воспроизведение измерений 06-A

[Отчёт](../../FOUNDATION_MAINLAND_MORPHOLOGY.md) · [Атлас](atlas.pdf) · [План до испытаний](PLAN.md) · [Сводка](verification.json) · [Первые попытки](worlds.csv).

Программа на `c179539ac4284f347db52cb7e380f991acf5e5fa`. Выполнять из корня репозитория на Node 22. Для анализа нужны Python 3, NumPy, SciPy, contourpy, matplotlib. Для теста браузера используются Playwright, Chromium и статический сервер из корня на 8775. D и OLD обозначают разные рабочие каталоги вне дерева Git. При повторном запуске на более позднем коммите подставьте в ledger.py фактическую ревизию пересобранных отчётов только после проверки идентичности кода. Скрипты отчёта кладут результаты рядом с собой.

## Карты и эксперименты

Временные диагностические инструменты применяются в изолированных процессах Node. В файлах карт для сравнения используются массивы внутри `fields`. В частности, `fields.volcanic` содержит именно приращение. Верхнеуровневое поле `volcanic` старого формата содержит уже относительную высоту.

```bash
set -eu
D=$(mktemp -d)
R=docs/context/review/mainland
M=tests/measure-worldgen-v1-causal-reconciliation.cjs
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1
node tests/worldgen-v1-finite-contact.cjs
node tests/worldgen-v1-selection.cjs
node tests/collect-worldgen-v1-browser-audit.cjs http://127.0.0.1:8775/ /usr/bin/chromium > "$D/browser.json"
python "$R/check_forms.py"
review=(2027808484 1168653571 1541067307 2027109451)
focus=(1541067307 2027109451)
sample=("${review[@]}" 42 3224355349)
node docs/context/review/selection/maps.cjs "$D" "${review[@]}"
python docs/context/review/selection/atlas.py "$D" "$D/admission.pdf"
node docs/context/review/author/project.cjs "$D"
mkdir -p "$D/review/author"
mkdir -p "$D/review/selection"
cp docs/context/review/selection/verification.json "$D/review/selection/"
cp docs/context/review/author/atlas.py "$D/review/author/"
python "$D/review/author/atlas.py" "$D"
sha256sum docs/context/review/{selection,author}/atlas.pdf "$D/admission.pdf" "$D/review/author/atlas.pdf"

export MAINLAND_OBSERVE=1
node "$M" --candidate default --admission --maps "$D/default" "${sample[@]}" > "$D/default.jsonl"
node "$M" --candidate default --admission --maps "$D/default" 2546155002 > "$D/extra.jsonl"
node "$M" --candidate mainland --admission --maps "$D/mainland" "${sample[@]}" 2546155002 > "$D/mainland.jsonl"
node "$M" --candidate mainland --admission --repeat --maps "$D/repeat" "${sample[@]}" 2546155002 > "$D/repeat.jsonl"
node "$M" --candidate mainland --admission --repeat 1205520015 1013904284 4083170950 2638811423 > "$D/supplement.jsonl"
for ctrl in span finiteAxis; do
  node "$M" --candidate mainland --admission --mainland-control "$ctrl" --maps "$D/$ctrl" "${focus[@]}" > "$D/$ctrl.jsonl"
done
for model in default mainland; do
  case "$model" in default) label=motion ;; mainland) label=aligned ;; esac
  ALIGN=plate_04,plate_08 node -r "./$R/motion.cjs" "$M" --candidate "$model" --admission --maps "$D/$label" 1541067307 > "$D/$label.jsonl"
  ALIGN=plate_04,plate_05 node -r "./$R/motion.cjs" "$M" --candidate "$model" --admission --maps "$D/$label" 2027109451 >> "$D/$label.jsonl"
  for field in upliftField platePressureField; do
    UNIFORM="$field" node -r "./$R/channel.cjs" "$M" --candidate "$model" --admission --maps "$D/$model-$field" "${focus[@]}" > "$D/$model-$field.jsonl"
  done
done
python "$R/stages.py" "$D"
```

[stages.json](stages.json) сохраняет хеши исходных и промежуточных полей, принадлежность к контактам, геометрию, региональные узлы, численные остатки и исходы. Контрфактуалы с `--mainland-control` и предзагрузкой используют имена базовых версий исключительно для запуска соответствующей цепочки. Они не являются самостоятельными поколениями мира или воспроизводимыми сохранениями.

## Матрицы

Для текущих данных положить каждый cases.jsonl из [C3](https://github.com/gdrclm/game/actions/runs/48965669078) и [06-A](https://github.com/gdrclm/game/actions/runs/48965669188) в `$D/ci/<имя-артефакта>.jsonl`. Стартовые 36 журналов из [05-E2-B](https://github.com/gdrclm/game/actions/runs/48934118099) — в `$OLD/artifacts` по такому же правилу. Файлы worldgen-*.json из основного CI [текущего](https://github.com/gdrclm/game/actions/runs/48965669090) и [исходного](https://github.com/gdrclm/game/actions/runs/48934118123) положить соответственно в D и OLD. После истечения срока хранения артефактов заново выполнить задания на соответствующих ревизиях. Полный состав и параметры заданий заданы в [основном workflow](../../../../.github/workflows/worldgen-v1-foundation.yml), [C3](../../../../.github/workflows/worldgen-v1-c3-replays.yml) и [06-A](../../../../.github/workflows/worldgen-v1-mainland.yml).

```bash
node "$R/resume.cjs" "$D" > "$D/resumed.json"
node "$R/carriers.cjs" "$D/ci" > "$D/carriers.jsonl"
python "$R/ledger.py" "$D" "$OLD"
python "$R/footprints.py" "$D"
python "$R/atlas.py" "$D"
pdftoppm -scale-to 800 -png "$R/atlas.pdf" "$D/page"
```

[measurements.jsonl.gz](measurements.jsonl.gz) содержит по две записи на каждый из 413 + 16 входов, сначала C3, затем 06-A. Внутри `morphology` поля `mask` и `before` — маски после и до абразии, base64 от zlib, по байту на клетку в порядке строк. [footprints.json](footprints.json) содержит измерения полос для этих пар. [supplement.jsonl.gz](supplement.jsonl.gz) — отдельные четыре дополнительных входа. [searches.jsonl.gz](searches.jsonl.gz) хранит журналы 37 + 37 серий с фактическими причинами, без экспортированного мира. Контрольная точка API для возобновления должна происходить из реального отменённого поиска.
