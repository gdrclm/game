# Проверка полей пакета и адресных снимков

[Исходный контракт](../../../../tasks/worldgen_docs_phase2/docs/Phase_2_Debug_And_Snapshots.md) · [Инструмент](root_snapshots.cjs) · [Проверка](root_snapshot_tests.cjs) · [Журнал](evidence/root-snapshots.json)

У `coldPressure` на 1541067307 есть 3035 значений. При прямой передаче распакованного `phase2ScalarField` в общий обработчик `createPhase2FieldSnapshot` получался `genericField` с пустым дескриптором. Владелец умеет читать готовый `fieldSnapshot`. Передаём ему исходное поле целиком, со строками собственных записей, диапазоном измерений, сводкой и происхождением. Сетка прямоугольных значений для адресного поля здесь не нужна. Физические структуры и условия приёмки не менялись.

## Повтор

Для уже проверенного [экспорта и холодного импорта](ROOT_IMPORT.md) в разных каталогах A и B использовать SHA-256 распакованного мира от независимого повтора. Хеш `places.json` для локального чтения другой. Инструмент просмотра не заменяет строгий импорт. Файл и самостоятельно вычисленный рядом хеш неизвестного мира не доказывают подлинность.

```sh
I=docs/context/review/phase2-lab
PIN=$(python -c 'import json,sys; print(json.load(open(sys.argv[1]))["sha256"])' "$B/import.json")
node "$I/root_snapshot_tests.cjs" "$A" "$PIN" > direct.json
node "$I/root_snapshot_tests.cjs" "$B" "$PIN" > replay.json
cmp direct.json replay.json
node "$I/root_snapshots.cjs" "$A" "$PIN" pressure climate.coldPressure > cold.json
node "$I/root_snapshots.cjs" "$A" "$PIN" rhythm recovery.recoveryTempo > tempo.json
node "$I/root_snapshots.cjs" "$A" "$PIN" pressure > index.json
node "$I/root_snapshots.cjs" "$A" "$PIN" rhythm 'mountainSystems:range/1/4/2822'
```

Последний адрес относится к 1541067307. Для другого мира взять полный `profileId` из индекса. В имени файла и снимка штатный обработчик нормализует знаки, включая дробную черту. В `payload.profilePreview` сохраняются неизменённые `recordType`, `recordId` и `profileId`. Аргумент `profiles` даёт коллекцию с охватом по типам. При чтении поля брать `payload.fieldArtifact.payload.field`. Для двух пакетов с одинаковым адресом различаются источник, пространство seed и идентификатор снимка.

## Результат T2

Имена извлечены из исходных контрактов [давления](../../../../tasks/worldgen_docs_phase2/docs/PressureFieldPackage.md) и [ритма](../../../../tasks/worldgen_docs_phase2/docs/EnvironmentalRhythmPackage.md) и сверены со [словарём](../../../../tasks/worldgen_docs_phase2/docs/Phase_2_Field_Contracts_updated.md). Идентификаторы записей взяты из [таблицы привязок](../../../../tasks/worldgen_docs_phase2/docs/Phase_2_Record_Binding_Contract.md). На каждом пакете проверены его штатная схема, все коды статусов, четыре сводки, состав профилей и раздельность полей.

|Пакет|Первичные поля|Строки владельцев|Сводные оси|Профили|Коллекции|
|---|---:|---:|---:|---:|---:|
|Давление|36|35 061|7|5650|1|
|Ритм|20|39 858|7|5650|1|

Всего 11 372 отдельных снимка. Просмотр не меняет байты канона. Проверки отрицательных входов включают чужую семью, отсутствующий адрес, неизвестное поле и подмену потока. Поддержка просмотра сохраняет доступ к числам и сводкам. Оценка их читаемости остаётся частью авторского тестирования. Снимки не входят в физический пакет, не управляют будущими фазами.
