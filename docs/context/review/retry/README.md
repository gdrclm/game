# Воспроизведение 05-E2-B

Код `0839e8a`, Node 22. Журналы получены на основной C3. Проверка Legacy выполняется отдельно. Каталоги NEW и OLD указывают на внешние рабочие каталоги, включая подкаталог artifacts.

* [verification.json](verification.json) хранит измерения первых попыток по seed, итоги, браузер, причинные проверки и новые физические хеши. Первые 397 определены семью группами в [исходной проверке](../selection/verification.json). Дополнительные транспортные и локальные контроли пересекаются с ними. Не суммируйте группы для подсчёта уникальных миров.
* [attempts.json](attempts.json) содержит упорядоченные серии в searches. Для каждой есть оригинальный метаотчёт previous, если запрос уже выполнялся. Причины географии включают значения, требования и источники. Для строгого отказа извлеките `evidence[String(seed)]` с отказавшими предикатами и ссылками. Один и тот же seed в разных опытах сверяется на равенство записи. Полные физические поля в журнал не входят. Для повторного запуска используйте API, сокращённый журнал не является контрольной точкой.
* [previous-holdout.json](previous-holdout.json) фиксирует строгие результаты и хеши последних 16 входов до изменения политики из предыдущей матрицы. Остальные 381 закреплены в [данных C3](../f8t/closure/independent-datum/c3-adoption-verification.json).

## Проверки

```sh
node tests/worldgen-v1-selection.cjs
node tests/worldgen-v1-gameplay-retry.cjs
node docs/context/review/retry/resume.cjs NEW
node tests/measure-worldgen-v1-causal-reconciliation.cjs --candidate default --repeat --admission --local-recovery 3271942068 1205520015 2638811423 > NEW/supplemental.jsonl
node tests/collect-worldgen-v1-browser-audit.cjs http://127.0.0.1:8775/ /usr/bin/chromium > NEW/browser.json
python docs/context/review/retry/ledger.py NEW OLD
```

Браузерный опыт требует запущенного статического сервера корня репозитория и Playwright. В NEW нужны также отчёты JSON из [основного CI](https://github.com/gdrclm/game/actions/runs/48934118123). Распакуйте каждый cases.jsonl из [36 заданий](https://github.com/gdrclm/game/actions/runs/48934118099) под именем `NEW/artifacts/<имя артефакта>.jsonl`. Для OLD нужны worldgen-independent-datum.json, worldgen-measured-port-roles.json и worldgen-seed-report.json из [прежнего CI](https://github.com/gdrclm/game/actions/runs/48930796535), [27 прежних заданий](https://github.com/gdrclm/game/actions/runs/48930796656) и два локальных файла 05-E2, real-42.json и supplemental.jsonl. Проверяйте имя workflow при скачивании. Для воспроизведения после истечения срока хранения используйте [инструкции 05-E2](../selection/README.md) на dd56b30 и [матрицу](../../../../.github/workflows/worldgen-v1-c3-replays.yml) на 0839e8a. Переменная C3_REPLAY_MODE равна default. Сравнение физических хешей использует все доступные ключи observation.hashes и пакеты успешных экспортов. Для первичной диагностики без старых артефактов сама матрица сверяет зафиксированные значения.
