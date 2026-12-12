# Воспроизведение 06-A2

[Отчёт](../../FOUNDATION_MAINLAND_TRANSMISSION.md) · [План](PLAN.md) · [Входы](sample.json) · [Атлас](atlas.pdf) · [Результаты по мирам](worlds.csv)

Ревизия программы `bc2e718e5d2d47503a54db0a560d7ffe00413954` плюс файлы этого отчёта. Из корня репозитория, Bash, Node 22.23.5, Python 3 с NumPy, SciPy, contourpy и matplotlib, little-endian. Для просмотра нужен Poppler. Диагностические команды пишут временные массивы в D, таблицы и атлас в каталог отчёта. Не включайте Python с отключёнными assert. Расчёт занимает несколько минут и требует около 2 ГБ свободного места.

```bash
set -eu
D=$(mktemp -d)
R=docs/context/review/transmission
export OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
node tests/worldgen-v1-ridge-load.cjs
node tests/worldgen-v1-finite-contact.cjs
python "$R/../mainland/check_forms.py"
node "$R/probe.cjs" > "$D/probe.jsonl"
cmp "$R/probe.jsonl" "$D/probe.jsonl"
read -ra seeds <<< "$(node -p "Object.values(require('./$R/sample.json')).flat().join(' ')")"
for mode in default mainland transmission; do
  MAINLAND_OBSERVE=1 node tests/measure-worldgen-v1-causal-reconciliation.cjs \
    --candidate "$mode" --admission --maps "$D/$mode" "${seeds[@]}" > "$D/$mode.jsonl"
done
node "$R/replay.cjs" "$D" > "$D/replay.jsonl"
node "$R/intervene.cjs" "$D"
python "$R/ledger.py" "$D"
python "$R/summary.py"
python "$R/atlas.py" "$D"
pdftoppm -scale-to 690 -png "$R/atlas.pdf" "$D/p"
```

Команды дают полное воспроизведение малой выборки без архивных временных файлов. При получении отчёта семь первых полных карт и строгих исходов для каждой из двух прежних моделей взяты из 06-A. Новые карты, независимые повторы и все вмешательства рассчитаны в этой работе. Список можно разбивать на непересекающиеся группы seed в аргументах `intervene.cjs`. Поиск и большие матрицы не требуются.

* [probe.cjs](probe.cjs) фиксирует максимум до сериализации и сравнивает два уровня силы с одинаковыми геометрией и направлением. [26 наблюдений](probe.jsonl) получены перед изменением и побайтно сверены после него.
* [intervene.cjs](intervene.cjs) подключается к владельцам только в памяти отдельного процесса. Маркеры кода проверяются. До выделения маски суши сохраняются массивы 128 × 256 Float64 и trace.json. Вмешательства не используются для экспорта, соблюдения игровых порогов или подбора. [replay.cjs](replay.cjs) повторяет пять штатных запусков без вмешательств.
* [ledger.py](ledger.py) сверяет входы, алгебру, хеши и строгие исходы с полным расчётом. В [журнале](interventions.jsonl.gz) на каждый seed и версию одна строка JSON. Внутри stage.entries по 20 состояний, включая base и restore. delta содержит RMS изменения каждого поля, flipped и areas измерены после решения уровня до абразии. bodyEffects относится к неизменным итоговым маскам данного варианта. shape содержит обе шкалы IoU и все тела от 819 клеток. Отсутствие пары записывается пустым полем в CSV и null в [сопоставлении](comparisons.json). changes показывает средние разности 06-A2 минус 06-A на потерянных и возникших участках суши. seaContribution равно старому уровню минус новый.
* [summary.py](summary.py) печатает выборочные медианы и сводку без исходных растров. [atlas.py](atlas.py) использует фактические знаковые высоты и промежуточные поля. Проверены все 12 растеризованных страниц. Оси, масштабы и порядок версий постоянны в каждой строке.
