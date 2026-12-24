# Источники погоды

[W2](../docs/context/review/phase2-lab/REANALYSIS.md) · `docs/context/review/phase2-lab/arco.py:field` и `ice.py:centres` → `blocks.py:make` → `wind2.py:evaluate,coherence`. W1 в `wind_analogues.py`. Оба метода исключены из экспорта. [[phase2]]

[Постановка и разделение](../docs/context/review/phase2-lab/WEATHER.md) · [[climate]] · [[phase2]] · [[water_cycle]]

## Наблюдение

В каталоге `docs/context/review/phase2-lab/` использовать следующие точки входа.

- `forcing.py:support` проверяет пределы конвекции и поток на сохранённых столбах.
- `buoys.py:fetch` сохраняет годовой ряд NDBC в рабочий каталог. Манифесты `evidence/buoys.json`, `evidence/extra.json`. Повторная загрузка нужна только при отсутствии исходников.
- `marine_observations.py:load` проверяет подпись, единицы и время.
- `usable` различает полноту входов, наличие температур воды и воздуха, применимость жидкой ветви.
- `runs` отделяет эпизоды от порывов, учитывает оба края и пропуски.
- `wind-receipt.py:receipt` сводит основные ряды отдельно от отложенных.

Нет автоматического перехода от регистрации ветра к шторму в мире. Не заполнять пропуски нулями.
