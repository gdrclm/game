# Project state · Paths WorldGen V1

<!-- phase2-active -->
## Сквозная проверка Phase 2

[Десять исходных миров](review/phase2-lab/WATER_FIELDS.md). Измерения 24 406 бассейнов связаны с владельцами давления и ритма отдельно от строгого импорта. На 51 526 пересечениях проверены временная последовательность и применимость к суше. Восстановлены отдельные числовые ветви. [Диагностика ветра](review/phase2-lab/SYNOPTIC.md) подтверждает улучшение совместности при 17,2 м/с на 2021 и отложенном 2018. Редкие штормы остаются неопределёнными. [Пределы переноса влаги](review/phase2-lab/LIFT.md) не дают основания отключать подъём. Строгий вход новых миров 0/10. Основная версия, прежние пакеты, 14 потоков, W и критерии неизменны.

[Контрольная точка](review/phase2-lab/CHECKPOINT.md) · [протокол](review/phase2-lab/PLAN.md)
<!-- /phase2-active -->

## Atlas-4 · утверждённые границы опыта

21 декабря 2026 · AUTHOR: утверждены B/B/B/B/B и все шесть направлений [Atlas-4](06_A2_M_ATLAS_4_GOAL.md) одним экспериментальным Goal: геология, географическая идентичность (разделение суши и общее подводное основание; горы по происхождению, связности, поднятию и относительному рельефу), ограниченная физика климата и независимые свидетельства штормов, все физически допустимые порты с отдельной стратегической оценкой, строгие контракты Phase 2, автономность WorldGen и проверка представлений. WorldGen самостоятелен; 2D изометрия — важный потребитель, не ограничение физической модели. Будущие системы не реализуются. Только worldgen/v1-foundation-closure, без merge/main, Phase 3 и переключения Causal Streams. Atlas-3 — контроль; внедрение не утверждено. Прежние указания о следующем Goal и ожидании выбора направлений ниже исторические.

[Итоги Atlas-4](FOUNDATION_ATLAS_4.md) и [ограничения](review/atlas5/CHECKPOINT.md).


21 декабря 2026 · AUTHOR: Paths остаётся двухмерной пошаговой игрой на регулярной изометрической клеточной сетке. Сферическая топология относится только к физическому макромиру WorldGen; не менять игровой рендер, камеру, сетку, спрайты или механики. Региональный и локальный handoff должен сохранять причинные свойства макромира и преобразовывать их в существующие 2D-контракты.

21 декабря 2026 · [Atlas-3 · совместный цикл](FOUNDATION_ATLAS_3.md) воспроизведён на четырёх корнях. Источник материала перенесён на сферу, девять запасов сбалансированы. [Команды](review/atlas3/README.md) · [12 страниц карт](review/atlas3/atlas.pdf). Географический допуск неизвестен, строгий вход Phase 2 отклонил 4/4. Подтверждения родства для крупных групп и пяти игровых оценок нет. Внедрение, Foundation Closure и F8/F9 открыты. Causal Streams, C3 и Atlas-2 без изменений.

21 декабря 2026 · AUTHOR: утверждены пять направлений Atlas-3 в едином экспериментальном Goal: сферическое происхождение предков с сохранением наследования, физическая идентичность гор и островов, ограниченная влажная конвекция и достаточность климата, стратегическая сеть, причинная интерпретация пяти игровых оценок. Внедрение не утверждено. [Активный Goal](06_A2_M_ATLAS_3_GOAL.md).

21 декабря 2026 · [Atlas-2](FOUNDATION_ATLAS_2.md) прошёл совместный лабораторный цикл. [Сравнение и команды](review/atlas2/README.md) · [12 страниц карт](review/atlas2/atlas.pdf). Четыре точных повтора, сохранены 14 потоков и W. На всех корнях допуск неизвестен, строгий вход Phase 2 заблокирован. Внедрение, F8/F9 и закрытие фундамента остаются открытыми. Causal Streams, C3 и Atlas-1 без изменений.

20 декабря 2026 · AUTHOR: утверждены все четыре направления доработки Atlas-2 в одном Goal: планетарная геология, гидрология впадин, уточнение климата, причинные потребители и стратегические маршруты. Atlas-1 сохраняется как контроль. [Активный Goal](06_A2_M_ATLAS_2_GOAL.md). Внедрение не утверждено.

20 декабря 2026 · [06-A2-M выполнен на стенде](FOUNDATION_PLANETARY_PRECIPITATION.md). Версия worldgen-v1-06a2m-atlas-1 соединяет сферическую сетку, два запаса конденсата и 12 полей потребителей. Четыре из четырёх расчётов воспроизведены. Три мира проходят условное измерение географии. Строгого экспорта M нет. Наследуемое происхождение рельефа остаётся прямоугольным, снег и вода во впадинах накапливаются. [Атлас](review/planetary/atlas.pdf) · [команды](review/planetary/README.md). Causal Streams остаётся основной. На момент отчёта новый Goal не был начат; Atlas-2 утверждён, реализация ожидается.

20 декабря 2026 · AUTHOR: выполнить все три утверждённых направления C/B/B в одном экспериментальном проходе 06-A2-M. Не ждать окончательной приёмки отдельного направления для начала остальных. Получить совместную экспериментальную версию, остаточные дефекты и калибровку перенести на следующую итерацию. Не отменяет материальный баланс, честность результатов и запрет на внедрение. [Goal](06_A2_M_PLANETARY_PRECIPITATION_GOAL.md).

20 декабря 2026 · AUTHOR: утверждены C → B → B: целая планета с общей физической топологией; отдельные физические климатические наблюдения с интерпретацией у действительных потребителей; ограниченное исследование разрешения переноса, образования, переноса и выпадения конденсата. Не утверждены конкретная сетка, численные параметры, ледниковая модель или внедрение. [Goal M](06_A2_M_PLANETARY_PRECIPITATION_GOAL.md).

19 декабря 2026 · [Вертикальный обмен A–D](FOUNDATION_VERTICAL_EXCHANGE.md) проверен на стенде. 18 трёхлетних прогонов, повтор четырёх входов, два исторических импорта и два подтверждённых географических отказа. Пики и накопление снега сохраняются. Наблюдения дошли до Phase 2 в отдельном процессе. На момент отчёта игровое отображение и физическая граница ожидали решения; направления утверждены 20 декабря, конкретные реализации открыты. Causal Streams остаётся основной. Knowledge Engine Lite и серверная интеграция Obsidian отложены. Сохраняются выборочное чтение и карта vault.

17 декабря 2026 · AUTHOR: исследовать конечное время вертикального обмена; исследовать согласованность атмосферных границ с географической топологией; передавать последующим фазам раздельные физические климатические параметры вместо универсального индекса. Конкретное замыкание, топология, единицы и агрегация требуют проверки. Внедрение в основную версию не утверждено. [Goal](06_A2_L_VERTICAL_EXCHANGE_GOAL.md).

[Баланс воздуха и холодное хранение](FOUNDATION_AIR_BALANCE.md) · [задание](06_A2_L_AIR_BALANCE_GOAL.md) выполнено на стенде. Согласованы потоки через грани, пропуски при нулевом спросе отделены от физических запасов. Четыре повтора, два экспорта и два географических отказа при частичном вмешательстве. Пики в горах, влияние топологии и интерфейс холода остаются открыты. Внедрения нет.

17 декабря 2026 · AUTHOR: полноценная серверная интеграция Obsidian отложена. Vault остаётся вспомогательной Markdown-картой; прямого API/MCP/Headless подключения нет. Экономия токенов не измерена. Выборочное чтение релевантных блоков вместо обязательного полного чтения стартовых документов — временная политика; действующие контракты сохраняются. Не блокирует WorldGen.

16 декабря 2026 · AUTHOR: утверждено последовательное развитие причинного водного цикла B → C → D: консервативный перенос атмосферного запаса, термодинамический отклик, замкнутый сезонный водный цикл. Единая архитектура с проверкой каждого уровня до перехода к следующему. Не использовать фиксированную дальность, квоты биомов или подгонку допуска. Полноценный атмосферный симулятор E не выбран. Разрешены изолированные эксперименты всех трёх уровней при обоснованных входах; внедрение в основную версию не утверждено.

[Водный цикл B → C → D](FOUNDATION_WATER_CYCLE.md) проверен изолированно по [заданию](06_A2_L_WATER_CYCLE_GOAL.md). На четырёх входах L сохраняется масса за 12 сезонов. Два строгих экспорта, два прежних географических отказа. До переноса нужны обоснование движения воздуха на сходящихся потоках и разделение холодного хранения и обеспеченности. Основная Causal Streams, историческая C3 и допуск без изменений.

**06-A2-L · диагностика завершена.** [Диагностика переноса влаги](FOUNDATION_HUMIDITY_TRANSPORT.md). На четырёх фиксированных сборках проверены маски, источники, ветер и рельеф. У 23 653 клеток нет местного или наветренного источника в четырёх пробах. При действующем затухании продолжение луча не выводит их из сухого диапазона. Модель передачи запаса утверждена как уровень B. Приложение и допуск без изменений.

16 декабря 2026 · AUTHOR: генератор создаёт собственные геологические предшественники и наследуемые причинные связи, а не реконструирует конкретные земные провинции. Природное разнообразие (снежные долины и горы, тропические леса, пустыни, умеренные области) возникает из исходных обстоятельств и результатов предыдущих фаз, а не из выбора готового типа материка. Земные данные ограничены ролью физических аналогов и калибровки. Историческая реконструкция K4 сохраняется как исследовательский результат, но перестаёт блокировать процедурный эксперимент.

[Задание 06-A2-L](06_A2_L_GOAL.md). Прежние указания о продолжении земной реконструкции ниже исторические.

**06-A2-L выполнен как ограниченный опыт.** [Результаты 06-A2-L](FOUNDATION_PROCEDURAL_ANCESTRY.md) · [Атлас](review/procedural/atlas.pdf). Подтверждена передача свойств девяти разделённых источников в 19 частей и сохранение запасов. Из четырёх миров со сдвигом прошёл один, два географических отказа и один игровой отказ Phase 2. Сухие внутренние области требуют отдельной проверки. Causal Streams основная, C3 историческая. F8/F9 открыты.

**06-A2-K4 · ограниченное исследование завершено.** [Первичные датировки](FOUNDATION_PROVINCE_PRIMARY_EVIDENCE.md). Нет локализованных анализов для африканской стороны целевой и контрольной пар. Данные не позволяют восстановить общую деформацию и баланс. K4 остаётся частичным.

06-A2-K · [Проверка реконструкции](FOUNDATION_PROVINCE_RECONSTRUCTION.md). На 200 млн лет движение не различает целевую и контрольную пары. На 550 млн лет связь заложена в дереве. Общее происхождение открыто. Causal Streams и историческая C3 сохранены. [Журнал K](06_A2_K_PROGRESS_LOG.md) · [Итоги K5–K10](FOUNDATION_GEOGRAPHIC_CONTINUITY_EXPERIMENT.md)

Карта Obsidian содержит по одной карточке на каждый файл js/ с точками входа и статическими связями. [Индекс](../../vault/00_INDEX.md). Для восьми задач проверен прямой маршрут от индекса к функции. [Проверка навигации](../../vault/NAVIGATION_CHECK.md). Источником действующих контрактов остаётся [CONTEXT_MAP](CONTEXT_MAP.md).

**14 декабря 2026 · [Переключение](FOUNDATION_CAUSAL_STREAMS_SWITCH.md) и [исправление климата](FOUNDATION_CLIMATE_REUSE_INTEGRITY.md) проверены раздельно.** Новые run, assess и select используют worldgen-v1-causal-streams. Импорт и продолжение требуют явную generationVersion. C3 и прежние версии воспроизводятся. На 42 две истории совпали до внешней отмены после восьмой попытки, принятого мира нет. При передаче готового климата сборка повторяет зависимые стадии. Пять предшествующих результатов на двух проверенных входах совпали с полным расчётом. На 1168653571 сохранён отказ Phase 2. На момент этой записи проба провинций ещё не началась; актуальные результаты приведены выше. F8/F9 открыты.

**Действующее решение · 14 декабря 2026 · AUTHOR: принять worldgen-v1-causal-streams основной версией для новых миров, сохранив точное историческое воспроизведение C3; исправить обнаруженный дефект наследования и пересчёта зависимых данных сейчас. Это не приёмка географии или исторической симуляции. [Основная версия новых миров](FOUNDATION_CAUSAL_STREAMS_SWITCH.md) — worldgen-v1-causal-streams. C3 доступна явно.** [Выполненное задание](CAUSAL_STREAMS_SWITCH_AND_CLIMATE_REUSE_CODEX_PROMPT.md) Прежние записи о необходимости авторского разрешения ниже исторические.

**14 декабря 2026 · [Проверка перехода](FOUNDATION_CAUSAL_STREAMS_ADOPTION.md).** База d0f0b09. Тогда основной была C3. [Авторский принцип](PATHS_CAUSAL_GEOGRAPHIC_EVOLUTION.md) закреплён для будущих потребителей. На шести входах causal дала два экспорта и два допуска. На 42 две формы подбора совпали до внешней отмены после пятой попытки. [Аудит](PHYSICAL_GEOGRAPHY_EVOLUTION_READINESS_AUDIT.md) выявил, что низкоуровневая сборка доверяет явно переданному устаревшему климату. Строгий запуск вычисляет его заново. Контрпример относился к состоянию до исправления. На момент проверки решение о переключении ещё ожидалось; 14 декабря получено. Историческая симуляция не реализована, F8/F9 открыты.

**Предыдущее решение.** 13 декабря 2026 · AUTHOR: разрешена отдельная новая версия генерации с точным сохранением исторической C3; исследовать полную причинную изоляцию всех 13 осей Phase 0 с сохранением Causal Canon Propagation. Phase 0–2 формируют физическую и природную основу; историческая, цивилизационная, культурная и сюжетная надстройки принадлежат последующим фазам. На момент решения основной была C3. Для новых миров с 14 декабря действует [Causal Streams](FOUNDATION_CAUSAL_STREAMS_SWITCH.md). Прежние остановки ниже исторические.

**13 декабря 2026 · [результат Phase 0](FOUNDATION_PHASE_0_CAUSAL_STREAMS.md).** Доступен явный worldgen-v1-causal-streams. На двух профилях 26 изменений сохранили адреса всех 14 потоков. Подтверждены три числовых пути. Для четырёх корней исходные пакеты и отказы Legacy и C3 воспроизведены. При переходе между версиями изменились все четыре поверхности. Из четырёх строгих запусков новой версии два успешны, у 42 отказ Phase 1, у 1168653571 отказ Phase 2. [Совместимость и ограничения](review/causal-streams/README.md) проверены локально. На той ревизии основной была C3. F8/F9 открыты.

**13 декабря 2026 · распространение канона.** [Авторский принцип](PATHS_CAUSAL_IDENTITY_FOUNDATION.md) · [Протокол](WORLDGEN_PHASE_EVOLUTION_PROTOCOL.md) · [Проверка Phase 0–1](review/canon-propagation/README.md)

На исходной C3 ревизии ed4c1f2 проверены два контролируемых перехода через порог стока. В одном случае сменились 12 назначений источника воды. В другом при нулевом притоке назначение источников сохранилось. Проверка изменчивости при закреплённых потоках меняет штормовой отклик и оставляет макрооснование прежним. Это диагностика на копиях. Полная независимость потоков при штатном изменении профиля остаётся открытой. Версия вывода, физика, допуск и последующие фазы не менялись.

**13 декабря 2026 · Phase 0, изоляция worldTone.** [Результат](FOUNDATION_PHASE_0_CAUSAL_ISOLATION.md) · [Повторение](review/tone-isolation/README.md) · [Граница внедрения](NEXT_ENGINEERING_MILESTONE.md)

На f5cfa3a проверена только лабораторная подпись без описательной категории. A/B/C дают одинаковые 14 потоков, поля и пакет географии. Оба исходных мира меняются при смене подписи. В лаборатории 2027808484 получил 0,24949347712928624 при пороге полезности 0,30 и остановился в Phase 1. 1168653571 сохранил строгий экспорт с другой картой. Действующая C3 воспроизвела оба прежних мира. Нужна явная граница версий при генерации, проверке и возобновлении. Внедрение остановлено до [решения автора](AUTHOR_REVIEW_QUEUE.md). Исполняемые файлы и политики прежние. F8/F9 открыты.

**Предыдущая проверка · 13 декабря 2026 · причинная идентичность Phase 0–1.** [Контракт](PATHS_CAUSAL_IDENTITY_FOUNDATION.md) · [Аудит и команды](PHASE_0_1_CAUSAL_IDENTITY_AUDIT.md) · [Инженерный план](NEXT_ENGINEERING_MILESTONE.md)

На исходной ревизии 0b92e18 при одинаковой числовой части подписи переход между двумя допустимыми описаниями меняет все 14 подсемян. При удержании потока диагностическое переименование сохраняет пакет географии. На 2027808484 C3 поворот следа при фиксированных пиках и жерлах меняет 755 признаков суши через региональный разлом. Отдельно целевая изрезанность меняет физическую береговую маску до допуска. В шести сохранённых J найдены минимум три неизоморфных графа контактов. Это структурное различие. Концептуальная вариативность пока не доказана. Новых пакетов, физической версии, изменения допуска и авторской приёмки нет. На той ревизии основной была C3. F8/F9 открыты.

**Предыдущая проверка · 13 декабря 2026.** [06-A2-J · материки](FOUNDATION_CONTINENTAL_EMERGENCE.md) · [Наследование](FOUNDATION_GEOGRAPHIC_MORPHOLOGICAL_INHERITANCE.md) · [06-B0 · допуск](FOUNDATION_DYNAMIC_ARCHIPELAGO_CONTRACT.md) · [Атлас](review/inheritance/atlas.pdf) · [Повторение](review/inheritance/README.md)

J reproduced all six I cases and corrected regional fault direction and final attribution in an isolated variant. Two strict reimports, four Phase 1 geographic stops, no admission in either series. The inherited source lacks a verified larger association of bodies. C3 was the default during J. New measurements and selection default to geography-admission-v2. Request geography-admission-v1 explicitly for historical checkpoints. No change to generator hashes on five pinned C3 controls. Review before widening or adopting.

**Prior checkpoint.** [06-A2-I segmented response](FOUNDATION_SEGMENTED_TECTONIC_VOLCANIC_SOURCES.md) · [Contract](review/segmented/CONTRACT.md) · [Checks](review/segmented/checks.json) · [Atlas](review/segmented/atlas.pdf) · [Replay](review/segmented/README.md)

Six isolated experimental worlds reached final coupled geography. Two strict Phase 2 exports replayed on import. Four geographic stops in Phase 1. No eligible worlds. Only one of seven large bodies meets connected support even at the upper transition bound. C3 stays canonical. No expansion, adoption or F8/F9 closure.

**Prior checkpoint.** [06-A2-H local material](FOUNDATION_LOCAL_MATERIAL_ATTRIBUTION.md) · [Contract](review/local-material/CONTRACT.md) · [Consumer ledger](review/local-material/CONSUMERS.md) · [Checks](review/local-material/summary.json) · [Atlas](review/local-material/atlas.pdf) · [Reproduction](review/local-material/README.md)

Local attribution and independent support replay verified on six 256 × 128 grids. Plate relabeling no longer changes the lab response. Two local layer hypotheses reverse both arc carriers on 2027109451 and change 221 wet/dry cells. Changing the hotspot source area changes three winners. Hold integration for [source and interaction decisions](AUTHOR_REVIEW_QUEUE.md). Laboratory results only, before abrasion. No world exports. All four versions remain unchanged from bc2e718. C3 stays canonical.

**Prior checkpoint.** [06-A2-G bounded inheritance](FOUNDATION_BOUNDED_GEOLOGICAL_INHERITANCE.md) · [Contract](review/bounded/CONTRACT.md) · [Eligibility](review/bounded/OPERATORS.md) · [Stocks](review/bounded/stocks.json) · [Support](review/bounded/native/support.json) · [Atlas](review/bounded/atlas.pdf) · [Reproduction](review/bounded/README.md)

Six matched windows and six 256 × 128 laboratory grids passed layer accounting, projection and coupled balance. Changing only the material classification at the hotspot candidate moves two volcanic chains. Plate-derived and body-derived support disagree in 109,038 cells even under extreme transition weights. Local attribution authorized in [§15](WORLDGEN_APPROVED_GEOGRAPHY_CALIBRATION.md). No integrated candidate or world admission results. All four versions remain unchanged from bc2e718. C3 stays canonical.

**Prior checkpoint.** [06-A2-F composite bodies](FOUNDATION_COMPOSITE_GEOLOGICAL_BODIES.md) · [Contract](review/composite/CONTRACT.md) · [Survey](review/composite/survey.json) · [Process ledger](review/composite/results.json) · [Atlas](review/composite/atlas.pdf) · [Reproduction](review/composite/README.md)

The isolated lab tested 169 allocations in six windows, including 39 false positive sediment reservoirs after profile aggregation. A single donor falls short on 376 of 573 observed crystalline budgets and 538 of 570 sediment budgets. All 744 coupled solves passed per replay. Physical attribution and an actual sink for displaced A1 remain open. No integrated candidate or admission tests. All four versions remain unchanged from bc2e718. C3 stays canonical.

**Prior checkpoint.** [06-A2-E inherited bodies](FOUNDATION_INHERITED_GEOLOGICAL_BODIES.md) · [Contract](review/bodies/CONTRACT.md) · [Spatial survey](review/bodies/spatial.json) · [Checks](review/bodies/results.json) · [Atlas](review/bodies/atlas.pdf) · [Reproduction](review/bodies/README.md)

The isolated lab verified 146 connected prototypes, six controls, 48 projected states and 192 coupled solves. The five inclusion classes account for only 1.186% of the observed A1 interface but exhaust the prototype’s possible substrate contacts. The author subsequently approved the full-area research mapping in §13. [Decision queue](AUTHOR_REVIEW_QUEUE.md). No integrated candidate, geographic tests or changes to the four generators, Phase 0 or admission. C3 stays canonical.

**Prior checkpoint.** [06-A2-D Earth analogue](FOUNDATION_EARTH_ANALOGUE_COUPLED_CRUST.md) · [Contract and sources](review/earth/CONTRACT.md) · [Figures](review/earth/figures.pdf) · [Reproduction](review/earth/README.md)

The isolated coupled balance passed on six laboratory grids under six conventions. The proposed global inventory convention gives T₀/H ≈ 1.2954. The author subsequently approved this convention for research in §12. Pairwise transitions in CRUST1.0 do not establish a coherent two-dimensional source. A strict local alternative stopped on four of six grids. No integrated candidate or world admission tests. All four versions remain unchanged from `bc2e718`, with C3 canonical.

**Prior checkpoint.** [06-A2-C equilibrium research](FOUNDATION_INHERITED_CRUST_EQUILIBRIUM.md) · [Contract and units](review/columns/CONTRACT.md) · [Atlas](review/columns/atlas.pdf) · [Reproduction](review/columns/README.md)

The bounded column prototype passed 12 analytical groups. Reversing plate velocities on six inputs preserves the unforced background and changes the active response. Different masses produce identical surfaces and water depths. V1 provides no independent inherited buoyancy scale. Integration is on hold for the [author’s source and scale decision](AUTHOR_REVIEW_QUEUE.md). No runtime change from `bc2e718`. C3 remains canonical. No 06-A3.

**Prior checkpoint.** [06-A2-B diagnosis](FOUNDATION_BROAD_SUBMARINE_SUPPORT.md) · [Aligned atlas](review/broad/atlas.pdf) · [Source ledger and reproduction](review/broad/README.md)

Program `bc2e718` remains unchanged. The six controls retain broad spatial variation without contact forcing. Their entire pre-volcanic background stays submerged at the original inventory. Material affinity supplies no calibrated column height. No new model or 06-A3 launch. C3 remains canonical. Joint research was subsequently authorized in [§10](WORLDGEN_APPROVED_GEOGRAPHY_CALIBRATION.md).

**Prior checkpoint.** [06-A2 transmission](FOUNDATION_MAINLAND_TRANSMISSION.md) · [Comparative atlas](review/transmission/atlas.pdf) · [Replay and interventions](review/transmission/README.md)

Program `bc2e718` retains C3 as default. The opt-in 06-A2 model transmits the measured ridge load separately from orientation. Only one of 13 worlds exports, none qualifies and nine of ten 06-A pairs disappear. No adoption or 06-A3 launch. The broader morphology question and F8/F9 remain open.

**Prior checkpoint.** [06-A morphology](FOUNDATION_MAINLAND_MORPHOLOGY.md) · [Paired atlas](review/mainland/atlas.pdf) · [Commands and evidence](review/mainland/README.md)

Program `c179539` preserves C3 as default. The opt-in finite contact experiment removes the false centreline load but fails the broader visual objective. In 150/237 comparable worlds shapes grew more alike and 790/800 large bodies touch the frame. Do not promote the candidate. No final author acceptance.

**Previous checkpoint.** [05-E2-B](FOUNDATION_GAMEPLAY_RETRY.md) implements `measured-suitability-v1` on `0839e8a`. Retry requires evidence for every failed predicate. Integrity, execution, unknown and unclassified failures take precedence. Checkpoints without the policy version are rejected. Strict gates and both physical versions are unchanged. [Contract](WORLDGEN_ADMISSION_CONTRACT.md). Active 06 awaits [author visual and causal review](FOUNDATION_AUTHOR_ACCEPTANCE.md). No F8/F9 closure or Phase 3 authorization.

C3 baseline (6 December 2026): 05-E1-C verified on `e7f65aa`. `worldgen-v1-c3` is the default foundation generator; use `worldgen-v1-legacy` for historical replay. C3 strictly exports 205/365 prior and 9/16 new worlds, with 36 and 2 expanded-geography positives. Both attempts match for all 381 unique seeds. The original 49 strict exports and 34 causal checks pass on the legacy version. The separate 05-E2 work is recorded below. [Adoption report and atlas](FOUNDATION_C3_ADOPTION.md) · [Foundation CI](https://github.com/gdrclm/game/actions/runs/47644484519) · [C3 matrix](https://github.com/gdrclm/game/actions/runs/47644484558).

On 12 December 2026 the 23 C3 matrix artifacts matched the committed ledger for all 381 distinct seeds and five transport repeats. Focused transport, local recovery and Chromium tests passed again on `ff32d44`. The [verification note](FOUNDATION_C3_ADOPTION.md#повторная-сверка-12-декабря-2026-г) records water balance before and after coastal modification.

## Current status

| System | Confirmed | Open |
|---|---|---|
| Phase 0 | 1,031 seeds, 14 namespaces, deterministic export | Causal streams are the creation default. Historical C3 retains the original signature. Internal profile dependencies remain open |
| Phase 1 | Signed relief, measured isolated inland water, source-checked routes and weather, physical passages, contact-model provenance, independently sourced material response on the common bed and regional split witnesses | Independent contact and datum adopted in C3; approved geographic admission and selection now active; richer sediment transport and dated physical state transitions remain outside this milestone |
| Phase 2 | Raw numerical axes separate from presentation contrast; path-local navigation weather; separate static burden, recovery channels and refuge opportunity | Relative physical indices, actual water losses/duration, attenuation, practical access and synchronized closure chronology; candidate-specific relief and tension/relief gameplay rejections remain separately recorded |
| V1 islands | Full footprints, stable IDs, origin, maritime connectivity, local environment | Area, interior, landfall and marine connectivity measured separately. No count gate in v2. Visual scale and functional diversity pending author review |

## Архив проверок и прежних инженерных заданий

Формулировки задач ниже фиксируют состояние на соответствующую дату. Для текущей работы использовать [действующий план](NEXT_ENGINEERING_MILESTONE.md) и [допуск v2](WORLDGEN_ADMISSION_CONTRACT.md).

## Historical pinned verification (before C3)

On `7d1d473`, 281/285 known strict exports and 14/16 fresh strict exports; all 281 prior exports retained, four old geographic rejections unchanged. Macro relief, tectonics and drainage hashes match on all 285 known; regional geometry/routes and Phase 2 rebuilt. 71/285 joint approved diagnostic among known attempts, not enforcement. 49 mandatory worlds, 34 causal checks, supplemental cohorts, Phase 0 audit and browser/runtime pass. Full CI on `07495e3`. [Pinned evidence](review/f8t/closure/reconciliation/causal-reconciliation-verification.json).

## Verified causal work

- G2: authoritative Phase 1 build validates marine legs against original graph and signed raster. Current marineGeometryVersion 1 requires survey and complete leg set; intake checks consistency/checksum; legacy packages retain explicit compatibility. A checksum is not an independent proof of physical truth. [05 evidence](FOUNDATION_FINAL_CAUSAL_AUDIT.md).
- R1: Phase 2 uses measured path-local weather relative to regional water background. On fixed geography 42, redistributing storm values affects traversing routes while a control route, pressure domains and recovery stay unchanged. These are relative weather signals, not dated closures.
- R2: canonical numerical pressure/rhythm axes use their own components; contrast remains separate as readabilityValue for existing presentation/design checks. Fixed-input tests distinguish independent raw axes from coupled presentation.
- 04-C recovery: q/(q+r) ordinary and l/(q+r) low-season support share maximum ordinary relief-density reference r within a world; route reentry separate. Relative support of another region can change if r changes at fixed local supply. Use raw measured densities for absolute comparison; do not claim real survival duration. [Recovery evidence](CRITICAL_RESIDUAL_RECOVERY.md).
- 04-B exact macro and island shelter/replenishment, source allocation and measured water-delivery path distributions; duration/attenuation/practical human budgets not measured. [04-B evidence](CRITICAL_IMPLEMENTATION_CLOSURE.md).
- 04-D shared-face alternative recovers three previous geography rejects with preserved 170 older exports; current hybrid conditional policy documented. [Geography evidence](CRITICAL_GEOGRAPHY_CLOSURE.md).

## 05-B outcome

1. `813476365` now exports. Its enclosed water cell is a measured inland drainage receiver with a local climate sample and preserved catchment links.
2. `3224355349` now exports. A longer island transect and two continental inlets are supported by raster outages on the original routes. The broader network can use other ports where the original marine lane is disconnected.
3. G1 experiment remains documented. An explicit test carrier shares the clipped, observed plate contact across uplift, subsidence, fracture and ridge orientation. The eight controls export under the candidate. On `2546155002` the preserved fault-born fragment disappears, and the actual geometry changes on the other controls. Canonical V1 keeps the previously verified contact policy.

The isolated water and coastal inlet records carry physical evidence for future consumers. The author subsequently accepted retention of the hybrid for V1; limits and experiment remain documented.

## 05-C outcome

- Verified inlet-based route dependencies now reach Phase 2 and the canonical route sequence. On `3224355349`, eight links are restored across seven routes, and removing only the new links reproduces the previous Phase 2 package.
- Reused the 05-B contact experiment and measured eight geography pairs for functional tradeoffs. The candidate reduces large-island capacity on `1122193213`, changes real alternatives and loses the protected fragment on `2546155002`. The hybrid remains canonical by explicit author decision; technical limits remain documented.
- Wind-band sensitivity has measurable effects on the local sheltered and replenished footprint, with fixed water access and navigation scores in the examined controls. Conditional physical models support the agreed Phase 1–2 scope. Exact macro scale and continent criteria stay open; hybrid retention accepted. [05-C sufficiency review](FOUNDATION_GAMEPLAY_SUFFICIENCY_REVIEW.md)

## 05-D outcome

- `4267626835` has two measured harbor inlets on unsampled port lanes, each disconnecting five already measured water links on the fixed raster. The sampled route is unchanged. This seed remains ineligible because there is no fully observed archipelago. `650853426` remains ineligible with zero mountains and six measured marine passages.
- The strict foundation path requires a published maritime chokepoint backed by measured water geometry. The diagnostic reports missing geography by cause. Seed identity and attempt semantics were unchanged in 05-D; new selection-until-success policy not implemented yet.
- At 0.25 macro-cell area, real landfall and a dry interior leave 30 candidates in one measured network in 217/217 accepted exports (203 prior +14 fresh). The proposed compact, typical and large ranges and the sensitivity to smaller stepping stones are documented for author review. [05-D admission and scale](FOUNDATION_GEOGRAPHY_ADMISSION_AND_SCALE.md)

## 05-E1 outcome

- Spatial continental support is fixed from typed tectonic sites before relief. The final signed raster supplies distinct continent-sized land bodies. Two old area-valid worlds have an oceanic second body; the previous two one-continent worlds still have only one large body.
- The candidate with one supported connected continental patch covering at least half of each of two major bodies passes 57/217 prior strict exports and 3/16 fresh, 60/237 attempted under combined candidate criteria (diagnostic only). This comparison leaves current strict seed semantics intact. The material-to-relief trial changed terrain and dependent exports, including Phase 2 rejection, and remains isolated from canonical geometry.
- Regional split witnesses preserve measured inherited and restored elevations at fault and erosion cuts. The other land component is identifiable even at the crop boundary. These records carry physical source evidence without an assigned historical era. [05-E1 crust and scale](FOUNDATION_CAUSAL_SCALE_AND_CRUST.md)

## 05-E1-B outcome and open gates

- The shared submarine bed precedes coastline emergence. Independently sourced crust affinity modifies the local response of the already deformed bed, in conserved pairs. The approved contact hybrid remains in use, and the active model is identical on all 237 known seeds.
- Material ablation reproduces previous packages on the three targeted seeds. The fault fragment on `2546155002` and the Phase 2 export of `16908799` survive. Source interventions on real worlds verify inherited beds, common volcanic parents and a separate erosion cut. [Report and atlas](FOUNDATION_CRUST_RELIEF_INTEGRATION.md).
- Approved geographic thresholds remain independently measured. Enforcement, structured rejection reasons and deterministic selection belong to 05-E2. The existing Phase 1 semantic check still rejects a world with fewer than two continents.
- The author requires a shared physical substrate and continuity from initial submarine terrain to emergence, separation or submergence. Computed stages supply source evidence and have no assigned dates. Sediment transport, dated physical transitions, water duration, and detailed crust properties retain separate owners. [Common surface direction](WORLDGEN_CAUSAL_ISLAND_SCALE_AND_ADMISSION.md#7-авторское-уточнение-о-первичной-геологической-поверхности) · [Calibration](WORLDGEN_APPROVED_GEOGRAPHY_CALIBRATION.md) · [Queued work](NEXT_ENGINEERING_MILESTONE.md).

Permanent author direction (2026-11-28): earlier phases remain open to future improvements driven by later features. Phase acceptance is a versioned baseline, not a permanent source-code freeze. Follow [phase evolution protocol](WORLDGEN_PHASE_EVOLUTION_PROTOCOL.md). The 05-C milestone applied this principle at the originating physical and package boundaries.

[Checklist](ACTIVE_CHECKLIST.md) · [High queue](HIGH_REASONING_REVIEW_QUEUE.md) · [Physical coverage](FOUNDATION_PHYSICAL_COVERAGE.md) · [Global goal](WORLDGEN_PHASE0_2_GLOBAL_GOAL.md). Historical checkpoints remain in reports and git.

## Архив · Next checkpoint — 05-E1-C (working engineering follow-up, 4 December 2026)

The author clarified gradual emergence from submarine geology/tectonics/relief in a casual model, with land and water sharing a causally evolved landscape. E1-B technical results remain pinned, not rejected. Known limit: in seed 2026 swapping derived macro route paths at fixed regional physical inputs changes island topology (75→66 bodies, 68→59 qualifying). E1-B also documents sea-level selection conditions and bounded coastal-only water feedback. These are the concrete focus of the follow-up; no new runtime or historical/ecological systems. The exact depth of sequential modeling and sediment transport is not an approved formula. Preserve independent admission requirements and evidence; 05-E2 is queued until the bounded causal gate is reconciled. [Author direction](WORLDGEN_CAUSAL_ISLAND_SCALE_AND_ADMISSION.md) · [Next engineering milestone](NEXT_ENGINEERING_MILESTONE.md).

## 05-E1-C implementation and open causal gate

Marine abrasion now requires a wet ocean source in the inherited macro patch. Debug rasters distinguish the bed after volcanic/fault input, wave lowering and the final result. The full ordering experiment gives a route-independent raster on 2026 and produces measured water detours from the refined geometry. Its Phase 2 regressions remain visible, with no changes to validators. The actual working branch retains the tested 05-E1-B route behavior with the separate physical wave fix.
The legacy sea-level search still uses two large land bodies as an input condition. A fixed-bed comparison showed its effect on emergence. Route integration and the independent water-level decision remain prerequisites for 05-E2. [Report and atlas](FOUNDATION_SUBMARINE_PHYSICAL_COHERENCE.md).

## Baseline before the 05-E1-C continuation (4 December 2026)

The verified `87a7d69` baseline recorded 249/253 known and 15/16 fresh old-contract strict exports. Joint approved diagnostic 63/253 known and 4/16 fresh (not enforcement). The independent-route experiment is not canonical (173/182 known, 47/49 mandatory); the verified ocean-source abrasion is canonical. Three outstanding tasks now have explicit reproduction and closure requirements: C2 geometry-before-routing and Phase 2 physical consumer reconciliation; C3 independent physical sea datum before admission; C4 polar marine climate provenance on 2165272924 (also fails E1-B, not introduced by abrasion). See [next milestone](NEXT_ENGINEERING_MILESTONE.md) and [E1-C report](FOUNDATION_SUBMARINE_PHYSICAL_COHERENCE.md). These are working engineering subdivisions of E1-C, not new author requirements or phase gates. No selector or F8/F9 approval.

## 05-E1-C continuation checkpoint

On `ea52847`, seed 2165272924 exports with the measured 71-cell climate source for `sea_04`. The pinned program exports 265/269 known and 16/16 new seeds, with identical packages for all 264 prior exports, 49 mandatory worlds and 34 causal checks. The two independent terrain trials remain out of the canonical pipeline. C2 preserves the raster under route ablation and finds a real missing terminal connection on 3073967311, but weighted physical routing still fails the existing mandatory Phase 2 distribution rule on 1715244351 and 4085637119. C3 balances a source-seeded normalized inventory without geographical feedback. Both trial inventories yield one continent on 42 and three strict exports in the same eight controls. [Report and atlas](FOUNDATION_SUBMARINE_CAUSAL_CLOSURE.md).

## Before the C2/C3 reconciliation

C1 and C4 are complete. C2a must represent actual stitched macro/regional water paths without rounding them into dry cells; 3073967311 exposes seven omitted terminal pairs. C2b rank-gap semantics and C3 treatment of formerly positive mandatory seed replays are approved by the author on 2026-12-04; code/contract implementation and verification remain pending. Physical inventory calibration is engineering work independent of eligibility; 1/32 and 1/16 are trial values. Proceed with source-correct route representation, approved causal validator reconciliation and physical calibration; no unsupported relaxation, canonical replacement or 05-E2 until engineering gates are verified. [Plan](NEXT_ENGINEERING_MILESTONE.md) · [Current evidence](FOUNDATION_SUBMARINE_CAUSAL_CLOSURE.md).

## Author policy approved — C2b / C3 (4 December 2026)

**AUTHOR, 4 December 2026.** Explicit response: «Различие давления и природных ритмов: Причинная независимость обязательна, числовое различие распределений диагностическое»; «Ранее обязательные контрольные seed: Допустить обоснованный отказ после изменения физики, сохранив причинные проверки и добавив пригодные положительные контроли». Both decisions are approved; implementation and evidence are pending. No F8/F9 approval, change to geographic thresholds, inventory calibration, or waiver of independent relief/gameplay/integrity requirements.

At that checkpoint, the program was `ea52847`: 265/269 known, 16/16 fresh, 49 mandatory and 34 checks under prior implementation; 67/269 and 4/16 joint diagnostics. No new code execution or test results are claimed by this documentation change. Next work: exact mixed-resolution route witnesses, hard causal validation with diagnostic rank-gap, independent physical water inventory and evidenced mandatory-seed dispositions with equivalent positive coverage. [Next milestone](NEXT_ENGINEERING_MILESTONE.md).


## Reconciliation evidence (5 December 2026)

C2a and C2b are in the working branch. The V2 stitched routes reconstruct all seven former terminal-pair witnesses on 3073967311 and preserve the fixed regional raster on 2026. Of 285 known seeds, all 281 strict exports and four prior rejections are preserved. All 49 mandatory worlds and all 34 causal checks passed in the pinned program audit. The fresh cohort exports 14/16. Seed 1855525601 has one continent under both versions. Seed 3289041870 fails the unchanged Phase 1 chokepoint-usefulness check after valid landfalls and much shorter bypasses replace the older measurements. C2b requires causal replay of pressure and rhythm and retains the previous rank predicate diagnostically.

C3 is experimental. The joint trial exports 101/285 known and 9/16 fresh seeds. Separate findings include measured continent-count failures, Phase 1 chokepoint usefulness and Phase 2 relief or other gameplay checks. The normalized water inventory lacks an independent vertical scale for V1. Original mandatory replay expectations remain intact. This is the remaining physical-order gate before 05-E2. [Reconciliation report, atlas and cases](FOUNDATION_SUBMARINE_CAUSAL_RECONCILIATION.md).

## Архив · Next executable work — finish C3 (5 December 2026)

C1/C2a/C2b/C4 verified; no further work on them except regression preservation. Two existing upstream feedback paths are confirmed: selectContinentalShoreline uses continent/offshore body targets, resolvePlateContactRelief uses the resulting geography to select a contact interpretation. Remove both with a source-justified upstream policy and independent water inventory. The experimental 101/285 result fixes nearest contacts and uses an unapproved normalized Earth-analogy column; it is not canonical and not an isolated sea-level effect. C3.1–C3.3 are engineering task labels for contact selection, water-state calibration and separate failure dispositions. Keep approved hybrid intent, independent gameplay validators, prior test coverage and numeric eligibility; no arbitrary conversion or target success rate. [Next plan](NEXT_ENGINEERING_MILESTONE.md).

## Independent geology and native datum candidate

The pinned candidate exports 161/301 known and 10/16 fresh cases. Twenty-one mandatory attempts have repeated, measured one-continent dispositions. The original local-recovery intervention succeeds on `3271942068`, which lacks expanded continental support. The supplemental `3224355349` fails Phase 1 chokepoint usefulness with a measured passage on the independent geometry. These coverage and contract issues keep C3 open. The default 49/34 and supplemental package hashes are identical to the prior verified run. [Full dispositions](FOUNDATION_INDEPENDENT_GEOLOGY_AND_WATER_DATUM.md#полный-прогон-и-готовность).

The current candidate on `2476569` measures two independently effective closures along one route after preserving the earlier section survey. It retains 166/301 known strict exports and gives 13/16 new strict exports with 16/16 reproducible outcomes. On `2638811423`, a fixed-surface closure of the sole measured link to a mainland segment supplies the local-recovery counterfactual on an eligible strict export. The regular replay has no mainland isolation zone. The author retained the strict-export requirement on `3224355349`, whose independent geography still gives chokepoint usefulness 0.2881 under the unchanged 0.30 rule. The candidate remains separate from the working program. [Results and comparative maps](FOUNDATION_INDEPENDENT_GEOLOGY_AND_WATER_DATUM.md#последовательные-горловины-и-географический-источник-восстановления).

## Архив · Current executable boundary — 6 December 2026

The bounded transport audit is complete. Revision `80dc3f6` repairs the trade-belt lookup of measured corridor ports. The 28 measured lanes, six selected routes and all five usefulness components on `3224355349` reproduce on the frozen physical surface. The independent run keeps one active passage and usefulness 0.2881, below 0.30. The required strict replay is still available in the working physical mode. C3 adoption stays open, and the controlled recovery result on `2638811423` remains separate from the normal replay. [Measured transport audit](FOUNDATION_INDEPENDENT_GEOLOGY_AND_WATER_DATUM.md#граница-внедрения-c3--измеренный-стратегический-транспорт).

Both CI workflows passed on `80dc3f6`. The working mode passed 49/49 worlds and 34/34 causal checks. Phase 0 and Phase 2 package hashes match the prior working program. The independent candidate kept 166/301 known strict exports and all three earlier holdout outcomes. The new independent cohort exported 10/16 with 16/16 reproducible outcomes. [Replay evidence](FOUNDATION_INDEPENDENT_GEOLOGY_AND_WATER_DATUM.md#регрессии-на-80dc3f6).

## Author decision before adoption — 6 December 2026

AUTHOR, 2026-12-06: «Допустить обоснованный отказ 3224355349, сохранить порог 0,30, независимую физику, исходный seed и равноценное положительное покрытие».

This explicitly supersedes the earlier seed-specific mandatory strict-export obligation for the independent C3 version only. Preserve legacy successful replay, original seed and measured causal assertions; expect the evidenced Phase 1 gameplay-suitability rejection (0.28812853676745054 < 0.30), not physical ineligibility or technical failure. Add equivalent eligible positive coverage of measured strategic passages, distinct closure effects and strict export. No threshold, geography, other gameplay or integrity gate changes; no blanket permission to reclassify other failures or retry them. Technical adoption is documented below.

## Verified C3 adoption and 05-E1-C closure

`3224355349` retains its strict legacy export and exact authorized C3 Phase 1 rejection (0.28812853676745054 at 0.30). Eligible worlds `1168653571` and `1541067307` cover real strategic closures, still-accessible ports, alternatives and distinct effects. C3 preserves 33 original causal checks directly. The reversible mainland closure on `2638811423` supplies the local-recovery intervention. The former natural positive remains in legacy.

Continental records now reflect component changes after marine abrasion. On `2269445513` this restores strict export. On `358850513` the new record count exposes the existing one-continent geography and produces a measured Phase 1 rejection. The regional surface is constructed before record projection; all 365 prior physical hashes match. The 29 remaining results among the 49 required C3 seeds are measured geographic failures. Other gameplay contract failures retain their hard gates. Author acceptance, F8/F9 and Phase 3 remain open. [Decision, controls and full ledger](FOUNDATION_C3_ADOPTION.md).

## 05-E2 verification — 12 December 2026

C3 retained all physical hashes and strict outcomes over 381 known seeds. Of 214 strict exports, 38 also passed geography. 40 passed geography independently. The 16 new requests gave 5 initial strict exports, 2 initial joint positives and 15 selected worlds in 112 total attempts. One series stopped on an additional Phase 1 contract. [Attempt logs](review/selection/attempts.json) · [Evidence](review/selection/verification.json). Legacy 49/34 preserved. C3 33/34 native plus the separate controlled mainland intervention. Earlier candidate-only statements are historical.

## Verified 05-E2-B — 12 December 2026

AUTHOR, 2026-12-12: «Продолжать поиск при доказанной игровой непригодности, сохраняя все пороги и обязательную остановку при технических, неизвестных и неклассифицированных ошибках».

[05-E2-B](FOUNDATION_GAMEPLAY_RETRY.md) implements `measured-suitability-v1` on `0839e8a`. Retry requires evidence for every failed predicate. Integrity, execution, unknown and unclassified failures take precedence. Checkpoints without the policy version are rejected. Strict gates and both physical versions are unchanged.

Both workflows passed on the code revision. All 397 earlier first attempts matched strict results, admission and available physical and package hashes. Of 397, 219 exported, 42 passed geography and 40 passed both. Among 16 new first attempts those counts were 11, 3 and 3. All 16 previous, 5 transport and 16 new searches succeeded in 122, 32 and 178 attempts respectively. No terminal fault in these series. Continuous and resumed histories agreed. Legacy 49/49 and 34/34, C3 33/34 native with the separate controlled recovery witness. [Evidence](review/retry/verification.json) · [Journals](review/retry/attempts.json).

## Completed 06 review packet · final acceptance withheld

The [packet](FOUNDATION_AUTHOR_ACCEPTANCE.md) pairs the four prior geography pages with [measured sources](review/author/atlas.pdf) for the same final rasters. Of 236 eligible bodies across the four illustrations, 49 have no local source cells. A missing inherited cold-pressure signal is kept distinct from zero pressure. Repeated geometric motifs, scale and local autonomy remain author questions. No changes to selection rules or simulation. No F8/F9 closure.

## Архив · Active 06-A — 12 December 2026

AUTHOR, 2026-12-12:
- Геометрия материков: Исследовать и доработать причины повторяемости.
- Происхождение и масштаб островов: Дополнительно исследовать причинную вариативность семейств и масштабов.
- Морские маршруты: Требуется дополнительная доработка.
- Автономность островов: Требуется дополнительное исследование автономности.

No final physical acceptance. Preserve approved thresholds, independent submarine-first causality, measured-suitability-v1 fail-closed policy and strict historical replay. No new size/origin quotas, arbitrary visual noise, forced water autonomy, new ecology or Phase 3. New physical candidates must have explicit version identity; keep C3 and legacy replay unchanged until separate verified adoption. Numerical shape metrics are diagnostic, not new author gates.

[Active plan](NEXT_ENGINEERING_MILESTONE.md). The measured source correction is implemented only in `worldgen-v1-06a-finite-contact`. On 413 paired inputs C3 and the experiment export 230 and 300 respectively. Joint admission is 43 and 80. The same 37 requests completed in 332 and 198 attempts. A separate 16-input holdout gave 0 and 2 joint passes. All three CI runs passed. Historical hashes, retry policy and strict refusals were preserved. 06-A visual sufficiency remains open. 06-B/C/D and repeat review remain queued.

## 06-A2 starting point — 12 December 2026

06-A finite-contact experiment corrected a false load axis but worsened median shape similarity and elongation; adoption blocked. C3 remains default. Three CI runs verified on c179539. Next bounded investigation isolates transmission of primitive tectonic and submarine-bed contributions; no full matrix until focused evidence. [Plan](NEXT_ENGINEERING_MILESTONE.md).

## 06-A2 focused result

The bed signal is measurable. Halving the local ridge amplitude leaves both older carriers unchanged downstream. The new reader restores that sensitivity, but the large bodies already disappear before marine abrasion. The remaining problem is independent support for broad relief away from narrow contact belts. No scientific or author basis for rescaling the bed. The tested paths and limitations are in the [report](FOUNDATION_MAINLAND_TRANSMISSION.md). Only bounded local tests were run for this program.

## 06-A2-B starting point

Investigate independent broad submarine support versus narrow contact deformation. No justified broad support mechanism established yet. C3 canonical, both experimental versions retained. Full matrices and CI deferred. [Plan](NEXT_ENGINEERING_MILESTONE.md).

## 06-A2-B result · 12 December 2026

Six controls, 138 diagnostic states. Before volcanism all 6615 dry cells of the ridge-load runs lie in the direct deformation footprint. With contact forcing disabled the three studied versions yield the same background per seed. The isolated initial bed channel has a transmitted height range below 0.030 versus minimum inventory 0.0667 (rounded). The empirical result for all background sources is limited to this cohort. No physical law or parameter was inferred from eligibility. The author gate concerns the source and vertical reference for inherited support. All four versions and existing thresholds stand.

## Investigated 06-A2-C

AUTHOR, 2026-12-12: «Исследовать совместную модель унаследованной геологической структуры и условного физического равновесия коры».

Joint model contract and bounded prototype pending. Approval is for research, not a particular law, parameter range, mandatory emergence without current tectonics, or candidate adoption. Preserve all four existing versions, C3 default, approved geography and gameplay thresholds, independent water inventory and fail-closed retry. No land-first construction, quotas, arbitrary elevation bonuses or calibration against admission. No new epochs asserted as actual history. [Plan](NEXT_ENGINEERING_MILESTONE.md).

## Investigated 06-A2-D

AUTHOR, 2026-12-12:
- Источник физических параметров: Исследовать нормализованную землеподобную модель толщины, плотности и компенсации.
- Водная нагрузка: Включить связанную водную нагрузку в проектируемую модель.

06-A2-C isolated column lab passed 12 analytical groups, rejected 24 invalid states; scale remains underdetermined. No integrated candidate. Research authorization, not approval of numerical ranges, Earth-to-V1 conversion, a specific domain generator, or adoption. C3 remains default; preserve all four historical versions, Phase 0 packages, independent water inventory, existing geography/gameplay thresholds and fail-closed retry. No fitting to emerged geography, no mandatory dry land without current forces. [Plan](NEXT_ENGINEERING_MILESTONE.md).

## Investigated 06-A2-E

AUTHOR, 2026-12-12:
- Вертикальная нормализация: Принять средний земной объём воды как исследовательскую конвенцию T₀/H ≈ 1,2954 при независимом запасе каждого seed.
- Пространственная геология: Исследовать генерацию целостных унаследованных геологических тел с последующей проекцией на клетки.

06-A2-D verified coupled water on isolated columns; 4/6 strict neighbor windows blocked. No integrated candidate. Research convention only, not canonical adoption or approval of horizontal scale, body geometry law, or new thresholds. Preserve all four existing versions, C3 default, Phase 0 packages, independent W and subseed, coupled water requirement, measured-suitability-v1 and all admission thresholds. No land-first construction, quotas, arbitrary elevation bonuses, tuning against geography, or fabricated historical epochs. [Plan](NEXT_ENGINEERING_MILESTONE.md).

## Investigated 06-A2-F

AUTHOR, 2026-12-12:
- Горизонтальная нормализация: Принять полную площадь земного аналога при 256 × 128 равновеликих макроклетках как исследовательскую конвенцию.
- Пространственная геология: Исследовать совместную модель составных геологических тел и причинных процессов формирования их переходных структур.

06-A2-E verified isolated projection and 192 coupled solves; direct-contact source assumption remains unsupported, no integrated candidate. Research authorization only. No approval of a particular process law, parameter range, spherical topology, gameplay distances or candidate adoption. Preserve all four existing versions, C3 default, Phase 0 packages, independent W/subseed, coupled water, measured-suitability-v1 and all admission thresholds. No land-first construction, quotas, arbitrary elevation bonuses, geography fitting or fabricated epochs. [Plan](NEXT_ENGINEERING_MILESTONE.md).

## Investigated 06-A2-G

AUTHOR, 2026-12-12: Исследовать ограниченную совместную модель обоснованного унаследованного состояния и причинных процессов с независимо определёнными источниками и материальным балансом.

06-A2-F verified isolated projection and 744 coupled solves per pass; single donor insufficient in 376/573 crystalline and 538/570 sediment transects; grouped profiles introduced 39 false local sediment stocks. No integrated candidate. Research authorization only. Declared inherited initial conditions need independent source justification, not reconstruction of every prior process. Unsupported optional processes remain disabled, not fabricated. Preserve all four existing versions, C3 default, Phase 0 packages, approved horizontal/vertical conventions, independent W/subseed, coupled water, measured-suitability-v1 and all admission thresholds. No land-first construction, quotas, arbitrary elevation bonuses, geography fitting, invented epochs or automatic adoption. [Plan](NEXT_ENGINEERING_MILESTONE.md).

## Investigated 06-A2-H

AUTHOR, 2026-12-12: Оставить тектонической плите кинематическую роль. Определять физические свойства по локальному геологическому материалу в фактической области воздействия, а континентальную опору — по тому же реестру геологических тел.

06-A2-G verified six full-size laboratory foundations, 869 bodies, all 48 mixed plate regions; no integrated worlds. Local source conflict and support attribution documented. Research authorization only; no approval of a particular mixture law or transition classification. Preserve all four existing versions, C3 default, Phase 0 packages, approved scales, independent W/subseed, coupled water, measured-suitability-v1 and all admission thresholds (including 819 cells, q > 0.5 and connected support >= 50%). No geography fitting, land-first construction, quotas, arbitrary elevation bonuses or automatic adoption. Unsupported optional material operators remain disabled. [Plan](NEXT_ENGINEERING_MILESTONE.md).

## Investigated 06-A2-I

AUTHOR, 2026-12-13:
- Механический отклик: Исследовать условную модель локальных согласованных участков контакта по контрасту кристаллического основания с сохранением массы всех слоёв в равновесии.
- Вулканические источники: Исследовать независимую область измерения до ранжирования и раздельный вклад фактических материалов без категориальных скачков.

H verified local attribution on six grids and 36 conditional pre-abrasion branches; no integrated worlds. I tested bounded proxies for both open operators. Research authorization only, not approval of a polarity law, footprint radius, mixture coefficients or candidate adoption. Preserve all four existing versions, C3 default, Phase 0 packages, approved scales, independent W/subseed, coupled water, measured-suitability-v1 and all admission thresholds. Preserve local material provenance and kinematic-only plate identity. No geography fitting, land-first construction, quotas, arbitrary elevation bonuses or fabricated mass transfers. Unsupported optional operators remain disabled. [Plan](NEXT_ENGINEERING_MILESTONE.md).

Six isolated experimental worlds reached final coupled geography. Two strict Phase 2 exports replayed on import. Four geographic stops in Phase 1. No eligible worlds. Only one of seven large bodies meets connected support even at the upper transition bound. C3 stays canonical. No expansion, adoption or F8/F9 closure.

## Архив · Queued 06-B0 — canonical archipelago policy revision

AUTHOR, 2026-12-13 — canonical decision superseding the mandatory 30-island rule: continue the integrated research model (option A): retain local contact segments and independent volcanic sources as provisional research approximations and investigate causal mismatch between continental substrate and emergent relief in 06-A2-J. C3 remains the canonical executable generator until candidate adoption is explicitly approved. Prioritize inherited and interconnected submarine tectonic structures, plate environment and faults as causal sources of archipelago formation. Approximately 30 emergent islands is a recommended reference, not a minimum, quota or mandatory single-network capacity. Island count must be able to vary dynamically with island-count and archipelago-area parameters through causal generation. Do not force bodies, delete excess islands or fit geometry to a target count. Distinguish all emergent island bodies from landfall-eligible bodies and connected transport capacity. Independent origins remain possible; proximity alone is not ancestry. Other approved thresholds and technical stop rules remain unchanged unless separately authorized.

Canonical design takes effect now; executable C3 admission remains historical until a versioned implementation is verified. Preserve historical generation/export hashes and old admission/retry/checkpoint semantics when explicitly requested; no silent reinterpretation of old checkpoints. The 30-island criterion must not cause rejection in the new policy, directly or indirectly through a disguised count gate. Audit existing archipelago existence, significance, capacity and connectivity checks; preserve independently justified gameplay/access requirements, do not silently waive other thresholds. Report conflicts requiring author decision.
06-A2-J bounded study recorded. 06-A3 remains gated. [Plan](NEXT_ENGINEERING_MILESTONE.md).


## Архив · Active 06-A2-J

Option A confirmed; 06-B0 is a bounded policy workstream, not a replacement for mainland research. See NEXT_ENGINEERING_MILESTONE.md. C3 remains executable default; I provisional. The versioned policy is implemented and locally verified. Physical intent mapping awaits evidence.
