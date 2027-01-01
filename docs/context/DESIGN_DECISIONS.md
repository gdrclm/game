# Design decisions and rejected shortcuts

## 24 декабря 2026 · AUTHOR — уточнения после промежуточного аудита Atlas-5 (B/B/B/B/B/B)

1. **Физическая достаточность.** Причинно достоверная процедурная модель с обоснованными упрощениями. Документировать область применимости, источники, погрешности и влияние на обязательные контракты. Не стремиться к максимальной точности как самостоятельной цели; не прекращать исследования, необходимые для обязательных критериев.
2. **Архипелаги.** Геологическое семейство (ранее утверждённые механизмы разделения суши и общего подводного основания) и географический архипелаг — отдельные, потенциально пересекающиеся сущности. Географическое объединение не доказывает родство; сохранять идентичность, связи и происхождение отдельно. Не отменять действующие критерии допуска и не вводить квоты.
3. **Стратегия.** Природные фазы определяют физическую доступность и потенциальную стратегическую значимость, а не окончательную историческую, политическую или экономическую роль. Последующие фазы реализуют этот потенциал; сейчас их не разрабатывать. Сохранять обязательные узкие места и действующий порог 0,30.
4. **Погода.** Допускается вероятностное возникновение событий из физически обоснованных условий температуры, влажности, давления, ветра, сезонности и географии, с воспроизводимым seeded источником и независимой проверкой причинной зависимости, частоты, длительности и интенсивности. Различать наблюдение и модельное событие; дождь или конвекция сами по себе не доказывают шторм. Не требовать полной атмосферы E; не заполнять неизвестные обязательные поля неподтверждёнными числами. Сохранить 14 потоков и W.
5. **Ресурсы.** Количество, доступность, качество в пределах модели, возобновляемость и сезонная устойчивость — природные свойства. Достаточность для конкретных обитателей определяется позднее относительно их потребностей. Ненулевой сток не доказывает полезное водообеспечение; не изобретать население, потребление или качество без источника. Сохранять обязательные поля давления и ритма Phase 2.
6. **Приоритет.** Параллельно развивать физический фундамент и восстанавливать полный сквозной pipeline Phase 2: реальные владельцы, обязательные коллекции, строгий вход, давление и ритм, все семейства валидации, экспорт/импорт и автономный региональный/2D handoff. Не ждать завершения всех физических исследований для независимых интеграционных работ. При блокере фиксировать точную зависимость и продолжать независимые задачи. Проверять оригинальные требования Phase 2, включая контраст, восстановление, планирование и gameplay projection, без реализации будущих систем.

Это нормативные авторские уточнения, а не подтверждение результатов Atlas-5, утверждение конкретной калибровки или разрешение на внедрение. Сохраняются предыдущие авторские решения, строгие критерии, исторические версии, запрет Phase 3/main/merge/переключения основной версии и отдельная авторская приёмка. При реальном конфликте обязательных требований запросить решение автора, не ослаблять их самостоятельно. Продолжить текущий Persistent с фактического checkpoint, без перезапуска Atlas-5.


<!-- phase2-active -->
## Сквозная проверка Phase 2

Инженерный эксперимент ограничивает магматическое раскрытие независимо доступным расплавом и перенос рыхлого осадка работой и зоной прибоя. Это не утверждённая калибровка.

Изменение знака растровой перемычки сравнивается с переносом всей сферы скоростью её собственной плиты. Для подводной связи измеряется изменение максимина высоты порога при снятии растяжения. Выход за локальную опору отделяется от двустороннего свидетельства. Никаких новых минимумов для допуска.

Для раздельного наблюдения жидкости и снега сублимация списывается из снежного запаса, делит с таянием один тепловой поток и возвращает пар во входной слой. Уровни конвекции делят одну массу. Старт конвекции, ливневое превышение, механический предел и собственно ветер учитываются отдельно.

Для проверки артефакта календаря восстанавливаются состояние девяти резервуаров, маска конвекции и незавершённые события с проверкой подписи. Интерполируется только заданная температура профиля на фиксированном давлении. Для следующего опыта необходима непрерывная термика на масштабе полного заданного цикла. Не выбирать длительность перехода по количеству бурь.

Портовые контакты инвентаризируются до выбора терминалов. Удаление подхода, разрыв двух сохранившихся портов, потеря связи сухих областей, обход и рост цены проверяются отдельно. Без штормового воздействия допускается только опыт с одной длиной. Две области материков по берегам не доказывают два самостоятельных бассейна.

Для прикладного чтения разрешение повышается только по исходному локальному оператору и с явным родителем. В углах сферической сетки различаются соседняя физическая ячейка и номер грани. Граничная копия несёт ссылку на тот же источник, её площадь и вода повторно не учитываются.

Штатные модели сравниваются по каждой записи с теми же физическими входами. Зафиксирован обратный скачок влажностного давления при переходе humid → wet. Экспериментальная проекция не принимает название режима за независимое измерение, доступ к ненулевому стоку за гарантированную воду или магматическое питание за частоту извержений. Отсутствие механических эпизодов в данных сохраняет оценку штормов неопределённой.

Все 1 146 начал ливней пришлись на смену профиля в Atlas-4. Для проверки календарной причины Atlas-5 сохраняет средние четырёх сезонов и сравнивает непрерывную полуволну с линейным переходом и исходной ступенью. Это ограниченный физический опыт, допуск мира и решения автора не меняются.

На переходных шагах пересчитываются насыщение, пороги влажной конвекции и тепловой обмен. Среднее за сезон, экстремумы и тёплые секунды различаются. Период наблюдения не сбрасывает состояние физики, открытые эпизоды или накопленные запасы.

Числовой лабораторный потребитель Atlas-5 разделяет величину и повторяемость. Проверены [отдельные вмешательства](review/atlas5/OWNER_PLAN.md) при неизменных порогах. Идентификаторы областей сопоставляются через общее физическое покрытие. По одной форме распределения осадков не выводится абсолютная поддержка.

Устойчивые адреса сферы первичны при интерпретации локальных величин. Подвижные области получают сводки с явными весами по площади. По контрольным опытам [Atlas-5](review/atlas5/SCALE.md) обратная замена местного теплового воздействия средней оценкой всей области создаёт ложные различия. Выбор календаря и способ интерпретации остаются лабораторными.

Ни один сезонный итог не доказывает одновременности открытия подхода и водного пути. В [Atlas-5](review/atlas5/HOURS.md) дополнительный путь подтверждается адресами, изменением разрешённых контактов и всеми шагами его использования. Стоимость и стратегическая роль проверяются отдельно. На первом шаге каждого сезона расчёт из локального запаса сам по себе не может подтвердить внешнее поступление.

Четыре водных наблюдения [Atlas-5](review/atlas5/SUPPLY.md) отделены от действующих оценок и друг от друга. Моментальный доступ не доказывает полезного объёма. Изменчивость озёр не измеряет выход речной воды за границы русла. Нулевой знаменатель оставляет отношение неопределённым. Контракты канона прежние.

По [сверке на десяти входах](FOUNDATION_ATLAS_5.md) средняя за сезон и температура на границе имеют разные роли. Доля почти сухих центров у экватора недостаточна для проверки потерь конденсации. Подтверждена проверяемая передача физического адреса в двумерную изометрию. Сквозная готовность требует полного штатного запуска.

Инженерное применение без смены авторских критериев. На обоих входах Phase 2 [проверяется](review/phase2-lab/CHECKPOINT.md) полный переданный отчёт Phase 1 по правилам владельца. Согласованность полей отчёта не подтверждает подлинность измерений. Для этого сохранено строгое воспроизведение.

Проекция читает проверенные профили и раздельные источники. Местное отклонение погоды вдоль линии нельзя повторно прибавлять к региональному уровню. В [анализе измерений](review/phase2-lab/WEATHER.md) различаются ветер и порывы, цензурированные и полные интервалы, отсутствие метеорологических данных и нулевое число эпизодов.

Береговые группы определены до обращения к генеалогии и ролям сети. Пересечение двух мер близости остаётся рабочей гипотезой. Локальная ошибка вероятности ветра не заменяет проверку совместности вдоль пути. [Данные W2](review/phase2-lab/REANALYSIS.md) исключают независимый выбор погодных блоков по ячейкам.

Стягивание региональной сетки разрешено в этом опыте для бинарной связности при проверке непрерывности каждого родительского адреса и всех граней. Длина пути требует исходной геометрии. Из средней доли насыщения при меняющейся ёмкости можно вывести только границы массы пара.

Инженерный результат, без изменения авторской политики. Водная потребность атмосферы над озером хранится отдельно от экспозиции суши. Учитывать порядок и точную территорию за одинаковые интервалы. Доказательство совместности ветра на одном пороге не распространяется автоматически на редкий шторм или навигацию.

Инженерный вывод из [геологического теста](review/phase2-lab/GEOLOGICAL_ROOT.md). В явной лабораторной версии оба класса переносятся одной матрицей напрямую. Вычитание из единицы не доказывает наличие или отсутствие донора. Амплитудный порог запасов не вводится. Прежние версии сохраняют своё поведение.

Инженерная граница [измерения маршрутов](review/phase2-lab/MARINE_LINKS.md). Общая акватория не доказывает участие архипелага, отсутствие выбранных линий не даёт оснований присваивать максимальное качество пути. В лабораторном вводе сохраняется неизвестная стоимость. Послойная проверка не заменяет проверку локально доступной массы пара. Это не решение о смене исполняемых версий.

Инженерная проверка [связей островов](review/phase2-lab/LOCAL_CONNECTIONS.md). Доступность пары в конкретный момент определяется общей открытой компонентой через две высадки. Длительность и стоимость пути требуют самостоятельного измерения. Перекрёстные окна объединяются по времени, без повторного счёта. Это сохраняет разделение географической группы, происхождения и выбранных стратегических линий.

Инженерный опыт [переноса влаги](review/phase2-lab/VAPOUR_SILL.md) сохраняет сухой поток и переносит лишь долю доступного интеграла насыщения. Счётчик наблюдённой активности проверяется по каждому шагу. Длительность локально доказанного обновления воды и длительность физической доступности сохраняются отдельно. Утверждение новой версии не предполагается.

В [испытании W4](review/phase2-lab/WIND_LOAD.md) различаются среднее пиковое давление за климатический период, погодная реализация и её совпадение с жидкой водой. Земной реанализ служит независимым аналогом. Полярные ошибки и выход за совместные границы наблюдений запрещают считать эту проверку достаточным основанием для подстановки в обязательные поля.

Технический результат [проверки записей](review/phase2-lab/RECORD_BOUNDARY.md). Для исходного и готового входа использовать существующие валидаторы физических записей и общие цели ссылок. Сломанная запись о море останавливает расчёт. Валидность диапазона не заменяет обоснование физического источника. Прежние пакеты совпали побайтово. Новых авторских критериев нет.

[Проверка передачи](review/phase2-lab/ENVIRONMENT.md) отдельно учитывает изменение первичного наблюдения, состава его группы и регионального результата на одинаковых адресах. Смешанные сочетания используются только для разложения реакции. Прежние миры не обновляются. Решения о смене потребителя или приёмке нет.

Ограничение [проверки профилей](review/phase2-lab/COLUMN_TEST.md). Измеренное распределение заданного запаса допускает изолированное испытание обмена над морем. Нельзя использовать неподтверждённое продолжение погодной зависимости или корректировать интеграл пара по пределу реанализа. Скорость, испарение и последствия требуют отдельной проверки. Решения автора о параметре нет.

На [сферическом берегу](review/phase2-lab/COAST_CLOCK.md) отдельно учитываются связь адресов и длина границы. В углу у одной пары бывают две отдельные грани. Наличие перехода у участка проверяется объединением временных окон. Фактическое место на линии и доступная доля берега сохраняются отдельно. Действующие настройки допуска не изменялись.

Исправлен [контроль площадей](review/phase2-lab/COVERAGE_GUARD.md). Независимые частичные разбиения могут иметь разные общие размеры. Сумма списываемых пересечений внутри одной пары разбиений не может превышать площадь получателя. В готовом пакете проверяются сохранённые сводки, полный дренаж проверяется до проекции. Критерии допуска прежние.

[Проверка островной проекции](review/phase2-lab/ISLAND_GUARD.md) использует только сохранённые измерения. Происхождение координат и полнота требуют исходной карты. Технический отказ на границе останавливает передачу. Пороги и версии генерации прежние.

Для [береговой связи](review/phase2-lab/OUTLETS.md) сток прикрепляется к конкретной последней паре адресов. Распределение по дочерним граням не измерено. Предельные подстановки [погодных условий](review/phase2-lab/COAST_OPPORTUNITY.md) изолированы от экспорта.

В [опыте двух слоёв](review/phase2-lab/MARINE_COLUMN.md) раздельно рассматриваются запас, контактный дефицит и действительное изъятие. Повторно наблюдаемый запас не служит годовой приходной энергией. Сверка [климатического напора](review/phase2-lab/WIND_TRANSFER.md) не подтверждает события. Это инженерные границы лаборатории, решения автора сохраняются.

Для лабораторных [береговых контактов](review/phase2-lab/REGIONAL_BEARING.md) отделены физически разрешённый уклон, наблюдаемый перепад двух подъячеек и действительная длина перехода. Ранг описательной привязки не доказывает стратегическую роль. Вариант не изменяет существующую генерацию.

Эксперимент [lab-spherical-weather-1](review/phase2-lab/WEATHER_RECORDS.md) использует ожидаемую нагрузку на всю акваторию, измеренную одновременную доступность и парные контакты берега. Среднее за год не доказывает календарь событий. 0,7 / 0,3 и прежние пороги сохранены. Обнаружено самостоятельное влияние подстрок в погодных читателях. Исторические алгоритмы воспроизводимы.

Для [лабораторных траекторий](review/phase2-lab/ALL_SHORES.md) ограничение на 10 стратегических опор применяется после полного физического охвата. Для минимума при фиксированных положительных ценах допустимо исключать подмножества с сохранением свидетелей. Длительность измеряется по исходному календарю. Цена пути и разовый сбор пересечения имеют разные источники.

Лабораторные перекрытия различают полную сеть, сохранность обеих пристаней и доступность моря между ними. Изолированная потеря подхода не подтверждает независимую горловину. Сохраняются физические обходы и [пределы наблюдения](review/phase2-lab/DETOURS.md).

Условный блок ветра сохраняет распределение по одному адресу, но рвёт одновременность. Опыты с целыми блоками остаются диагностикой в [SPELLS.md](review/phase2-lab/SPELLS.md).

Только лабораторный формат 3 сверяет путь сферы с независимым источником. Водосборы передаются в `riverBasinIds`, пространственная последовательность в `through`. [Схема и ограничения](review/phase2-lab/ROUTE_WINDOWS.md).

Для лабораторной проверки [событий ветра](review/phase2-lab/WIND_MEMORY.md) переносить условный ранг между временными блоками. Годовой напор W4 сохраняет собственную шкалу. Редкие события пока недостаточно подтверждены.

Для лабораторной [изоляции](review/phase2-lab/ISOLATION.md) разделены относительная опора в своём теле и доступ к материку во времени. Острова сохраняют все связи. Отсутствие пути учитывается существующим пределом при нормировании. Физической цены в этом состоянии нет.

Для [проверки погоды на линии](review/phase2-lab/WIND_LINES.md) сначала пересекать окна всех адресов в исходном календаре. Доля длины под ветром и время одновременного присутствия имеют разные знаменатели. Сохраняется отдельная шкала W4.

[Проверка давления и ветра](review/phase2-lab/WIND_GAUGES.md) различает широтную опору и наблюдавшееся среднее. Изменение состава групп при переобучении нельзя считать самостоятельным причинным эффектом давления. Варианты остались проверочными.

[Проверка общей сетки](review/phase2-lab/WIND_AREA.md) использует фактические веса пересечения при анализе масштаба. Приёмная сетка для сравнения не участвует в создании мира. Диагностировать отдельно выход из группы и отсутствие физического аналога.

[Разделение воды и доступа](review/phase2-lab/SITE_RESOURCE.md) оставляет внутренние участки вне береговых секторов в балансе тела. Испарение, дефицит, наличие пути, пополнение и время пересечения заданы раздельно. Неизмеренный отклик при отсутствии возможности обмена отличается от нулевого.

[Удалённость погодных условий](review/phase2-lab/WIND_NEIGHBORS.md) используется только для оценки переноса. Квантили 2018 года не участвуют в возникновении событий или допуске.

Для [переправ](review/phase2-lab/ISLAND_LINES.md) физические окна собственной акватории передаются отдельно от доступности с пересадкой и стратегической роли. Временная открытость не предполагает заданной скорости судна.

[Временные характеристики](review/phase2-lab/WIND_TIMING.md) принадлежат конкретному шагу и области уровней. Сохраняются суммы и знаменатели, отдельно отсутствие события и отсутствие опоры на вычисление отношения.

[Потенциал поддержания связей](review/phase2-lab/ARCHIPELAGO.md) измеряется подтверждённым временем внутри фактического окна. Отсутствие знания о происхождении воды в граничный шаг не закрывает физическую переправу. Показатель не задаёт историю поселения.

[Внешняя граница](review/phase2-lab/MAINLAND_SUPPORT.md) принадлежит телу. Грань с затопленным соседом внутри того же тела сохраняет признак преграды без морской прибавки. При сохранении физической опоры возможна адресная повторная проверка путей. Изменение целей требует их пересчёта.

[Ветер по времени](review/phase2-lab/WIND_ADDRESSES.md) хранит наблюдённую частоту, область опоры и условные отношения раздельно. Сама ссылка на море не является свидетельством события в полосе. Это экспериментальная граница ввода Phase 1.

[Стратегическая проекция](review/phase2-lab/STRATEGY.md) связывает проход с линией при доказанном эффекте закрытия и доступности. Принадлежность общему архипелагу остаётся контекстом. Название роли не усиливает числовой сигнал. Это лабораторное исправление передачи. Определение географического допуска и правила авторской приёмки сохранены.

[Авторский порядок завершения Phase 2](PHASE_2_PERSISTENT_MANDATE.md) фиксирует объём, приоритеты, постепенную эскалацию испытаний и отдельные шлюзы. WX-1 не даёт основания заменить измеренные события средним ожиданием.

[Проверка адресной привязки](review/phase2-lab/PROFILE_BASELINE.md) разделяет всю достижимость в справочном графе и доказательства конкретного сигнала. Полная производная сводка требует последней проверки независимо от статуса summary.

[Проба PH-2](review/phase2-lab/RECOVERY_FIRST.md) переносит дождь и таяние в месте действия и использует входящие грани сферической сетки для диагностики укрытия. Известная неполнота интервала отмечается отдельно.

Для PH-1 в экспериментальной сборке собственное наблюдение сохраняет свой адрес. Косвенные данные требуют измеренного пересечения или доказанного транспортного эффекта. Полный граф справочных ссылок сохраняется.

Окна наземной работы и возврата PH-4 отнесены к фактически сухим адресам и шагам. Экспозиция не пересчитывает уже измеренные доли подпитки и убежищ. Лабораторный повтор от физической сборки отдельно от сохранений Causal Streams.

Интервалы работы выбранной линии и возможность сообщения через любой набор путей имеют разные носители. При передаче в ритм сохранять источники и не начислять доступность обхода самому прямому маршруту.

Проверяемое окно NAV-1 требует общих открытых шагов трассы. Благоприятное время выделено по сохранённому сильному ветру. Это не меняет физическую проходимость или критерии транспорта для будущих потребителей.

Поля ритма в [опыте WX-1](review/phase2-lab/STORM_TRANSFER.md) описывают реализованные за один год начала и повторения. Долгосрочную частоту применять нельзя. Условные показатели без знаменателя не определены.

[Проверка HAZ-1](review/phase2-lab/HAZARD_CHANNELS.md) отделила локальную механическую нагрузку от ритма событий и сравнительной диагностики других опасностей. Изменение ограничено экспериментальной сборкой.

В [эксперименте PH-5](review/phase2-lab/OWNER_ADDRESSES.md) отсутствие пересечения с путём исключает навигационное слагаемое из местной оценки. Измеренное закрытие остаётся наблюдением.

[Контрольная точка](review/phase2-lab/CHECKPOINT.md) · [протокол](review/phase2-lab/PLAN.md)
<!-- /phase2-active -->

## Atlas-4 · утверждённые границы опыта

21 декабря 2026 · AUTHOR: утверждены B/B/B/B/B и все шесть направлений [Atlas-4](06_A2_M_ATLAS_4_GOAL.md) одним экспериментальным Goal: геология, географическая идентичность (разделение суши и общее подводное основание; горы по происхождению, связности, поднятию и относительному рельефу), ограниченная физика климата и независимые свидетельства штормов, все физически допустимые порты с отдельной стратегической оценкой, строгие контракты Phase 2, автономность WorldGen и проверка представлений. WorldGen самостоятелен; 2D изометрия — важный потребитель, не ограничение физической модели. Будущие системы не реализуются. Только worldgen/v1-foundation-closure, без merge/main, Phase 3 и переключения Causal Streams. Atlas-3 — контроль; внедрение не утверждено. Прежние указания о следующем Goal и ожидании выбора направлений ниже исторические.

Утверждены направления исследования, не конкретные коэффициенты, пороги, схемы или внедрение. Автономность и причинная идентичность мира имеют приоритет над конкретным представлением.


21 декабря 2026 · AUTHOR: Paths остаётся двухмерной пошаговой игрой на регулярной изометрической клеточной сетке. Сферическая топология относится только к физическому макромиру WorldGen; не менять игровой рендер, камеру, сетку, спрайты или механики. Региональный и локальный handoff должен сохранять причинные свойства макромира и преобразовывать их в существующие 2D-контракты.

21 декабря 2026 · AUTHOR: утверждены пять направлений Atlas-3 в едином экспериментальном Goal: сферическое происхождение предков с сохранением наследования, физическая идентичность гор и островов, ограниченная влажная конвекция и достаточность климата, стратегическая сеть, причинная интерпретация пяти игровых оценок. Внедрение не утверждено. [Активный Goal](06_A2_M_ATLAS_3_GOAL.md).

20 декабря 2026 · AUTHOR: утверждены все четыре направления доработки Atlas-2 в одном Goal: планетарная геология, гидрология впадин, уточнение климата, причинные потребители и стратегические маршруты. Atlas-1 сохраняется как контроль. [Активный Goal](06_A2_M_ATLAS_2_GOAL.md). Внедрение не утверждено.

20 декабря 2026 · AUTHOR: выполнить все три утверждённых направления C/B/B в одном экспериментальном проходе 06-A2-M. Не ждать окончательной приёмки отдельного направления для начала остальных. Получить совместную экспериментальную версию, остаточные дефекты и калибровку перенести на следующую итерацию. Не отменяет материальный баланс, честность результатов и запрет на внедрение. [Goal](06_A2_M_PLANETARY_PRECIPITATION_GOAL.md).

20 декабря 2026 · AUTHOR: утверждены C → B → B: целая планета с общей физической топологией; отдельные физические климатические наблюдения с интерпретацией у действительных потребителей; ограниченное исследование разрешения переноса, образования, переноса и выпадения конденсата. Не утверждены конкретная сетка, численные параметры, ледниковая модель или внедрение. [Активный Goal](06_A2_M_PLANETARY_PRECIPITATION_GOAL.md).

17 декабря 2026 · AUTHOR: исследовать конечное время вертикального обмена; исследовать согласованность атмосферных границ с географической топологией; передавать последующим фазам раздельные физические климатические параметры вместо универсального индекса. Конкретное замыкание, топология, единицы и агрегация требуют проверки. Внедрение в основную версию не утверждено. [Goal](06_A2_L_VERTICAL_EXCHANGE_GOAL.md).

16 декабря 2026 · AUTHOR: утверждено последовательное развитие причинного водного цикла B → C → D: консервативный перенос атмосферного запаса, термодинамический отклик, замкнутый сезонный водный цикл. Единая архитектура с проверкой каждого уровня до перехода к следующему. Не использовать фиксированную дальность, квоты биомов или подгонку допуска. Полноценный атмосферный симулятор E не выбран. Разрешены изолированные эксперименты всех трёх уровней при обоснованных входах; внедрение в основную версию не утверждено.

[Задание](06_A2_L_WATER_CYCLE_GOAL.md).

Инженерный результат. [Водный цикл B → C → D](FOUNDATION_WATER_CYCLE.md) проверен только в лаборатории. Сохранение массы не гарантирует корректность осадков при предписанной сходимости ветра. Шов X и потенциальный обмен со льдом оставлены диагностическими контролями. Переключение генератора не принято.

**Исследование 06-A2-L.** [Диагностика переноса влаги](FOUNDATION_HUMIDITY_TRANSPORT.md). При нулевых первых чтениях одно увеличение числа наветренных проб при прежних весах не позволяет достичь 0,34. Расстояние до воды не заменяет проверку положительных источников. Передача запаса соседям утверждена как уровень B.

**Лабораторное решение 06-A2-L.** [Результаты 06-A2-L](FOUNDATION_PROCEDURAL_ANCESTRY.md). Предок задаёт наследуемое свойство и происхождение локальных запасов при создании. Соседство и имя не создают родство. Перенос подтверждается адресами фрагментов и балансом. Косвенные климатические признаки не доказывают снег или лес. Промышленная версия без изменений.

16 декабря 2026 · AUTHOR: генератор создаёт собственные геологические предшественники и наследуемые причинные связи, а не реконструирует конкретные земные провинции. Природное разнообразие (снежные долины и горы, тропические леса, пустыни, умеренные области) возникает из исходных обстоятельств и результатов предыдущих фаз, а не из выбора готового типа материка. Земные данные ограничены ролью физических аналогов и калибровки. Историческая реконструкция K4 сохраняется как исследовательский результат, но перестаёт блокировать процедурный эксперимент.

**REJECTED · K4.** Совпадение групп движения и заданный родитель в дереве вращений недостаточны для назначения общего происхождения материала. **OPEN.** Независимые геологические свидетельства. [Проверка реконструкции](FOUNDATION_PROVINCE_RECONSTRUCTION.md).

**AUTHOR · 06-A2-K.** Принцип [Geographic Inheritance Progression](PATHS_CAUSAL_GEOGRAPHIC_EVOLUTION.md). **WORKING.** Перенос соседних многослойных профилей внутри владельца служит исследовательским вмешательством. **REJECTED.** Автоматическое объединение по соседству, одному полигону или сходству формы. [Основания](FOUNDATION_INHERITED_GEOLOGICAL_PROVINCES.md).

Labels: AUTHOR = explicit author direction in available discussion; CONTRACT = repository specification; WORKING = agent's provisional implementation or workflow; OPEN = needs further evidence/author decision. No claim that this captures all prior chat decisions.

| Status | Keep | Reject |
|---|---|---|
| AUTHOR | 14 декабря 2026 · AUTHOR: принять worldgen-v1-causal-streams основной версией для новых миров, сохранив точное историческое воспроизведение C3; исправить обнаруженный дефект наследования и пересчёта зависимых данных сейчас. Это не приёмка географии или исторической симуляции. [Основная версия новых миров](FOUNDATION_CAUSAL_STREAMS_SWITCH.md) — worldgen-v1-causal-streams. C3 доступна явно. | Скрытая миграция, устаревшие производные данные, случайная регенерация независимых структур |
| AUTHOR | 14 декабря 2026 · [Causal Geographic Evolution](PATHS_CAUSAL_GEOGRAPHIC_EVOLUTION.md). Наследовать физическое состояние. Изменять отношения только через их действительные причины в последующем состоянии. | Назначать следствие по названию события, уравнивать транспортное, политическое и физическое соединение, переписывать исходный мир. |
| CONTRACT | [Повтор климатической стадии](FOUNDATION_CLIMATE_REUSE_INTEGRITY.md) в сквозной сборке. При переданном климате сохранить входы предшествующих стадий, вычислить климат и зависимые результаты заново. | Подтверждать применимость готового пакета по ID, переданной версии или хешу от вызывающей стороны. |
| WORKING | [Проверка перехода](FOUNDATION_CAUSAL_STREAMS_ADOPTION.md) поддерживает явную версию для новых расчётов. Переключение выполнено 14 декабря. Для импорта и продолжения обязательна явная версия. | Перенос старых попыток на другую версию или повторное использование прежнего климата по одному ID. |
| WORKING | [Изоляция адресов Phase 0](FOUNDATION_PHASE_0_CAUSAL_STREAMS.md) в явной версии worldgen-v1-causal-streams с phase0-streams-v1. C3 по явному запросу. | Скрытая миграция, адресация от описания или числовой подписи в новой версии, вывод о причинности по смене хеша. |
| AUTHOR | 13 декабря 2026 · AUTHOR: разрешена отдельная новая версия генерации с точным сохранением исторической C3; исследовать полную причинную изоляцию всех 13 осей Phase 0 с сохранением Causal Canon Propagation. Phase 0–2 формируют физическую и природную основу; историческая, цивилизационная, культурная и сюжетная надстройки принадлежат последующим фазам. На момент решения основной была C3. Для новых миров с 14 декабря действует [Causal Streams](FOUNDATION_CAUSAL_STREAMS_SWITCH.md). | Скрытая смена старой версии, пересев вместо причинного воздействия, историческая надстройка в Phase 0–2 |
| AUTHOR | [Causal Canon Propagation](PATHS_CAUSAL_IDENTITY_FOUNDATION.md). Любое изменение обстоятельств может распространяться через реальные зависимости без гарантии или ограничения масштаба. Сохранять независимые потоки. Объективный канон предшествует интерпретации. Воздействие общества на среду возможно через последующие процессы. | Подмена последствий пересевом, обязательный глобальный эффект или ретроспективная правка географии |
| AUTHOR | [Причинная идентичность](PATHS_CAUSAL_IDENTITY_FOUNDATION.md) возникает из обстоятельств, наследования и взаимодействия при устойчивых законах. Субъективная реакция в будущем зависит также от опыта и знаний. | Назначение темы до генерации, родство по соседству, тождество общей географии и предписанной судьбы |
| WORKING | [Аудит Phase 0–1](PHASE_0_1_CAUSAL_IDENTITY_AUDIT.md) отделяет эффект адресации потока от физического вклада. [Лабораторная изоляция worldTone](FOUNDATION_PHASE_0_CAUSAL_ISOLATION.md) устраняет зависимость и меняет прежние миры. Отдельная версия разрешена 13 декабря; конкретная схема и приёмка остаются открытыми. | Скрытая замена подписи, переиздание замороженных миров или автоматическое принятие J |
| AUTHOR | Emergent contextual facts from probabilities and prior culture/environment/history | Selecting prewritten NPC grave stories as canonical facts |
| AUTHOR | No combat; non-combat survival, crafting, exploration and investigation | Combat RPG or loot primarily for fighting |
| AUTHOR | Settlements and populations can move by physically possible maritime routes, remain, divide, perish or adapt; later occupation and territorial transfer arise from context and history | Fixed settlement-to-land identity, automatic flight/death, unconditional takeover, scripted wars or migration stories |
| AUTHOR | Distinct personal, elite, institutional and population trajectories; small individual circumstances emerge from earlier physical and historical causes | Copy collective fate to all actors, preset cowardly ruler, invent personal lore at NPC realization |
| AUTHOR | Independent detective pillar; separate early test slice | Reducing detective to survival modifiers or a collect-and-click quest |
| AUTHOR | Any earlier phase remains extensible or correctable when later features reveal new requirements; closure is a verified baseline | Treat accepted phases as permanently untouchable; fabricate missing upstream facts in late consumers |
| AUTHOR | After islands are ready, allow underwater exploration, mysteries and consequences to extend the same causal world through existing phases | Separate underwater history/geography with conflicting facts; require the entire underwater feature before current island completion |
| AUTHOR | Earlier physical landscape states and tectonic changes can leave causal material, historical and cultural traces across generations | Static-only conceptual world, fabricated prehistoric witnesses, legends treated as canonical physical truth |
| AUTHOR | Turn-based detective strategy; high-precision independently meaningful physical inputs enable future gameplay systems | Reduce physical detail to decorative map/lore or replace useful source measurements with coarse labels solely because consumers are not yet implemented |
| AUTHOR | Gameplay-facing physical sufficiency: coherent conditional numerical models, deep strategic/historical consequences, limited erosion detail | Scientific realism as an independent goal; deep realistic excavation/geological investigation as a current pillar; loss of useful causal data |
| AUTHOR | V1 admitted worlds require physical mountain systems and measured maritime chokepoints; retain current tectonic hybrid; settle playable island macro scale before foundation closure | Empty mandatory geography, fabricated records, premature tectonic replacement, defer scale to local realization |
| AUTHOR | Island sizes arise from tectonics, latitude-related processes (working interpretation) and plausible physical history; minimum two continental-crust-supported continents; select seeds until success | Size quotas or post-hoc resizing, area-only oceanic continents, arbitrary retry cap or hidden substitution |
| CONTRACT | Full causal sequence 0–26 with bridge 17.5; reduce density in V1 | Skip religion, mentality, memory or history to get playable islands faster |
| CONTRACT | Phase 17.5 translates established history into gameplay-facing biases | Late runtime invents why island/merchant/ruin exists |
| CONTRACT | Social states via existing/scoped narrative channels, debug separately | Automatic liar/trust icons, hover overlays, new UX without approval |
| AUTHOR | Ordinary/ironic dialogue, autonomy, cultural contradiction | All dialogue is functional exposition; all events tragic; effects-only humor |
| AUTHOR | Offline instantaneous NPC text target | Online per-turn model dependency as default |
| AUTHOR | Flat ornamental readable isometry, modularity, visual rhythm | Full-field small detail noise, generic dark fantasy or photorealism |
| WORKING | Causal counterfactuals with fixed local randomness, negative controls | Different random seeds as sole proof of causality |
| WORKING | Maritime demand modifies value of existing supported routes; provisional 0.20 coefficient | Arbitrarily changing physical coastline because maritime dependence increases |
| WORKING | Preserve coastJaggedness default 0.5 from existing bounds | Inventing an undocumented global control or declaring it approved art/design |
| WORKING | Separate author and technical gates | Declaring product ready from fixture tests |
| OPEN | Actual strength/distribution of strategic influences, additional channels | Premature tuning before real seed evidence |
| OPEN | Exact production blocks 3–5, NPC model and detailed visual refs | Filling gaps with invented decisions |

## Feedback protocol
Record new author decisions with date, source (chat excerpt or approved summary), scope, invariant, affected files/contracts, proposed regression and approval state. If rejected, record reason and what would justify reopening. Keep current decision rather than endless duplicate logs. Refer to detailed source docs in CONTEXT_MAP.md.

## Author decision — historical settlement continuity (2026-11-27)

Source: current project discussion; author explicitly requested that communities may migrate by sea, remain and perish, and that other communities may later occupy their land, through conflict, partition, responsible relocation or culturally/religiously/everyday motivated circumstances. This is an approved historical-generation principle, not approval of a particular algorithm or story. [Detailed direction and proposed acceptance checks](SETTLEMENT_MIGRATION_AND_TERRITORIAL_CONTINUITY.md). Scope: Phase 3–17 causal history, 17.5 evidence projection, 18–25 materialization; Phase 0–2 remain physical inputs. Historical wars are possible, not player combat. Specific event schema, rates, population resolution and ownership law remain design/contract work for their phases.

Author clarification (2026-11-27): a leader may abandon a population that later perishes and live on an allied continent. Keep individual and collective outcomes causally separate. This is an illustrative possible outcome, not a mandatory scenario. [Actor continuity and proposed checks](SETTLEMENT_MIGRATION_AND_TERRITORIAL_CONTINUITY.md#5-расхождение-коллективной-и-личной-судьбы-дополнение-автора-2026-11-27).

## Author decision — reversible phase development (2026-11-28)

Source: current project discussion. The author requires the ability to improve earlier phases while developing later phases and adding new features. This is a permanent development principle across 0–26, not permission to reverse generation causality or mutate a frozen world instance. [Phase evolution protocol](WORLDGEN_PHASE_EVOLUTION_PROTOCOL.md) records the proposed engineering workflow and compatibility requirements. No specific versioning system, cache invalidation engine or save migration implementation is approved or claimed implemented by this decision.

## Author direction — underwater extension (2026-11-28)

The author identifies future underwater content, mysteries and consequences as a concrete test of reversible phase development after islands are ready. Preserve a path to extend existing causal owners without replacing the concept. [Underwater extension direction](WORLDGEN_UNDERWATER_EXTENSION_DIRECTION.md). Specific gameplay, simulation and rendering scope remain open; this does not add implementation to 05-B.

## Author direction — landscape history and memory (2026-11-28)

The author requires the possibility of earlier heights, crust states and tectonic changes whose consequences and accounts can reach later generations as legends and other memory. [Landscape history and memory](WORLDGEN_LANDSCAPE_HISTORY_AND_MEMORY.md). Separate physical chronology, historical consequences, material traces and fallible knowledge; prehistoric events cannot have human eyewitnesses. Specific temporal model and schemas remain open. Current 05-B scope unchanged.

## Author clarification — numerical causal foundation (2026-11-28)

The author emphasizes turn-based detective strategy and the value of highly precise indicators for later gameplay systems. Evaluate physical detail as reusable quantitative input, not solely landscape appearance or narrative flavor. [Numerical causal foundation](WORLDGEN_NUMERICAL_CAUSAL_FOUNDATION.md). Exact units, formulas, resolution, tolerance and player-facing mechanics remain open; this clarification does not add current runtime implementation or waive technical gates.

## Author clarification — gameplay-facing physical sufficiency (2026-11-28)

The author accepts conditional physical quantities in a 2D game, rejects deep realistic excavation/geological investigation as the intended gameplay direction, and requested recording the gameplay-based Phase 1–2 prioritization. [Scope and working criteria](WORLDGEN_GAMEPLAY_PHYSICAL_SUFFICIENCY.md). Preserve numerical causality and existing data; defer unsupported simulation depth. Does not approve the existing hybrid, change continent or island scale contracts, or grant F8/F9 acceptance.

## Author decision — mandatory geography and macro island scale (2026-11-28)

Author explicitly selected mandatory mountains, mandatory maritime chokepoints, retaining the current extensible tectonic model, and determining playable island size at macro level now. [Approved principles and implementation boundary](WORLDGEN_V1_GEOGRAPHY_AND_ISLAND_SCALE.md). G1 policy accepted; not a universal physical correctness claim. Numerical scale and admission/retry behavior remain to be designed and reviewed, no F8/F9 approval inferred. 05-D is next.

## Author decision — causal scale, continental crust and selection until success (2026-11-28)

Author explicitly requires causal island sizes linked to tectonics, «эваторности» (working interpretation: latitude/equatorial conditions), plausible historical separation, seed attempts until success and at least two continents with a separate continental crust requirement. [Direction](WORLDGEN_CAUSAL_ISLAND_SCALE_AND_ADMISSION.md). Supersedes 05-D size-composition targets, area-only admission and four-attempt proposal. Exact numerical size/crust calibration remains open; strict diagnostic replay retained as engineering approach. No F8/F9 approval.

## Author decision — approved numerical geography and causal coupling (2026-11-29)

Each of at least two separate continent-sized bodies must have >=50% connected continental support. Minimum island 0.25 macro-cell area with actual landfall, dry 2×2 and nonempty cardinal interior; 30 distinct qualifying bodies in one marine network, smaller connectors retained. Continue causal integration of crust into relief now, not just post-generation classification. [Approved calibration](WORLDGEN_APPROVED_GEOGRAPHY_CALIBRATION.md). Prior contact hybrid remains; exact new physical formula not approved. 05-E1-B next, then 05-E2. No F8/F9 approval.

## Author clarification — coherent island size structure (2026-11-29)

Author welcomes logical gradual size variation, clarifying that this is not an island-by-island increasing sequence but a structure of similarity/continuity. Preserve causally related geomorphological scale families, meaningful transitions and justified contrasts; no ordering by role, monotonic constraint, quota, post-hoc resizing or new numeric admission gate. [Approved calibration §4](WORLDGEN_APPROVED_GEOGRAPHY_CALIBRATION.md). E1-B assesses actual geography and source-driven effects; no new formula approved.

## Author clarification — submarine-first coherent physical evolution (recorded 2026-12-04)

AUTHOR: continents and islands gradually arise from submarine geology, tectonics and relief in a casual approximation of natural processes. Land and water spaces (rivers, lakes, seas, straits) are mutually coherent manifestations of the evolving physical landscape, not independently generated shapes. Preserve common physical sources and justified independent origins, distinguish actual water-driven modification from mere derived routing. [Author direction §§7–8](WORLDGEN_CAUSAL_ISLAND_SCALE_AND_ADMISSION.md) · [Calibration §5](WORLDGEN_APPROVED_GEOGRAPHY_CALIBRATION.md). The exact algorithm, duration, step count, sediment model and chronological contract remain WORKING/OPEN. Existing numeric admission, approved contact hybrid and explicit F8/F9 gates are unchanged. E1-B verification is preserved; engineering follow-up 05-E1-C is queued before E2 to test the strengthened causal requirement.

## Author decisions — causal validation and mandatory seed replay (2026-12-04)

**AUTHOR, 4 December 2026.** Explicit response: «Различие давления и природных ритмов: Причинная независимость обязательна, числовое различие распределений диагностическое»; «Ранее обязательные контрольные seed: Допустить обоснованный отказ после изменения физики, сохранив причинные проверки и добавив пригодные положительные контроли». Both decisions are approved; implementation and evidence are pending. No F8/F9 approval, change to geographic thresholds, inventory calibration, or waiver of independent relief/gameplay/integrity requirements.

The old sorted summary gap is retained as diagnostic, not a standalone rejection or proof of independence. Hard validation of source integrity, actual causal distinction, separately mandated contrast/relief/gameplay relevance remains. An evidenced physically ineligible former positive seed may become an expected negative under the new physical model, with legacy result, deterministic reproduction, original causal tests and additional eligible positive controls. Do not shape the physical world to preserve old positive seeds. [Calibration §6](WORLDGEN_APPROVED_GEOGRAPHY_CALIBRATION.md) · [Phase 2 validation](../../tasks/worldgen_docs_phase2/docs/Phase_2_Validation_updated.md) · [Plan](NEXT_ENGINEERING_MILESTONE.md).

## Author decision — C3 strategic transport replay (2026-12-06)

AUTHOR, 2026-12-06: «Допустить обоснованный отказ 3224355349, сохранить порог 0,30, независимую физику, исходный seed и равноценное положительное покрытие».

This explicitly supersedes the earlier seed-specific mandatory strict-export obligation for the independent C3 version only. Preserve legacy successful replay, original seed and measured causal assertions; expect the evidenced Phase 1 gameplay-suitability rejection (0.28812853676745054 < 0.30), not physical ineligibility or technical failure. Add equivalent eligible positive coverage of measured strategic passages, distinct closure effects and strict export. No threshold, geography, other gameplay or integrity gate changes; no blanket permission to reclassify other failures or retry them. Technical adoption is verified on `e7f65aa`. [Calibration §7](WORLDGEN_APPROVED_GEOGRAPHY_CALIBRATION.md) · [Measured adoption](FOUNDATION_C3_ADOPTION.md).

## Author decision — selection retry policy (2026-12-12)

AUTHOR, 2026-12-12: «Продолжать поиск при доказанной игровой непригодности, сохраняя все пороги и обязательную остановку при технических, неизвестных и неклассифицированных ошибках».

[05-E2-B](FOUNDATION_GAMEPLAY_RETRY.md) implements `measured-suitability-v1` on `0839e8a`. Retry requires evidence for every failed predicate. Integrity, execution, unknown and unclassified failures take precedence. Checkpoints without the policy version are rejected. Strict gates and both physical versions are unchanged.

## Author decision — 06 physical review (2026-12-12)

AUTHOR, 2026-12-12:
- Геометрия материков: Исследовать и доработать причины повторяемости.
- Происхождение и масштаб островов: Дополнительно исследовать причинную вариативность семейств и масштабов.
- Морские маршруты: Требуется дополнительная доработка.
- Автономность островов: Требуется дополнительное исследование автономности.

No final physical acceptance. Preserve approved thresholds, independent submarine-first causality, measured-suitability-v1 fail-closed policy and strict historical replay. No new size/origin quotas, arbitrary visual noise, forced water autonomy, new ecology or Phase 3. New physical candidates must have explicit version identity; keep C3 and legacy replay unchanged until separate verified adoption. Numerical shape metrics are diagnostic, not new author gates.

## Author decision — 06-A2-B joint inherited crust research

AUTHOR, 2026-12-12: «Исследовать совместную модель унаследованной геологической структуры и условного физического равновесия коры».

Approval is for research, not a particular law, parameter range, mandatory emergence without current tectonics, or candidate adoption. Preserve all four existing versions, C3 default, approved geography and gameplay thresholds, independent water inventory and fail-closed retry. No land-first construction, quotas, arbitrary elevation bonuses or calibration against admission. No new epochs asserted as actual history.

## Author decisions — 06-A2-C Earth analogue and coupled water

AUTHOR, 2026-12-12:
- Источник физических параметров: Исследовать нормализованную землеподобную модель толщины, плотности и компенсации.
- Водная нагрузка: Включить связанную водную нагрузку в проектируемую модель.

Research authorization, not approval of numerical ranges, Earth-to-V1 conversion, a specific domain generator, or adoption. C3 was the default during this study. Preserve all four historical versions, Phase 0 packages, independent water inventory, existing geography/gameplay thresholds and fail-closed retry. No fitting to emerged geography, no mandatory dry land without current forces.

## Author decisions — 06-A2-D volume convention and inherited bodies

AUTHOR, 2026-12-12:
- Вертикальная нормализация: Принять средний земной объём воды как исследовательскую конвенцию T₀/H ≈ 1,2954 при независимом запасе каждого seed.
- Пространственная геология: Исследовать генерацию целостных унаследованных геологических тел с последующей проекцией на клетки.

Research convention only, not canonical adoption or approval of horizontal scale, body geometry law, or new thresholds. Preserve all four existing versions, C3 default, Phase 0 packages, independent W and subseed, coupled water requirement, measured-suitability-v1 and all admission thresholds. No land-first construction, quotas, arbitrary elevation bonuses, tuning against geography, or fabricated historical epochs.

## Author decisions — 06-A2-E area convention and causal composite bodies

AUTHOR, 2026-12-12:
- Горизонтальная нормализация: Принять полную площадь земного аналога при 256 × 128 равновеликих макроклетках как исследовательскую конвенцию.
- Пространственная геология: Исследовать совместную модель составных геологических тел и причинных процессов формирования их переходных структур.

Research authorization only. No approval of a particular process law, parameter range, spherical topology, gameplay distances or candidate adoption. Preserve all four existing versions, C3 default, Phase 0 packages, independent W/subseed, coupled water, measured-suitability-v1 and all admission thresholds. No land-first construction, quotas, arbitrary elevation bonuses, geography fitting or fabricated epochs.

## Author decision — 06-A2-F bounded inheritance and material processes

AUTHOR, 2026-12-12: Исследовать ограниченную совместную модель обоснованного унаследованного состояния и причинных процессов с независимо определёнными источниками и материальным балансом.

Research authorization only. Declared inherited initial conditions need independent source justification, not reconstruction of every prior process. Unsupported optional processes remain disabled, not fabricated. Preserve all four existing versions, C3 default, Phase 0 packages, approved horizontal/vertical conventions, independent W/subseed, coupled water, measured-suitability-v1 and all admission thresholds. No land-first construction, quotas, arbitrary elevation bonuses, geography fitting, invented epochs or automatic adoption.

## Author decision — 06-A2-G local material and kinematic plates

AUTHOR, 2026-12-12: Оставить тектонической плите кинематическую роль. Определять физические свойства по локальному геологическому материалу в фактической области воздействия, а континентальную опору — по тому же реестру геологических тел.

Research authorization only; no approval of a particular mixture law or transition classification. Preserve all four existing versions, C3 default, Phase 0 packages, approved scales, independent W/subseed, coupled water, measured-suitability-v1 and all admission thresholds (including 819 cells, q > 0.5 and connected support >= 50%). No geography fitting, land-first construction, quotas, arbitrary elevation bonuses or automatic adoption. Unsupported optional material operators remain disabled.

## Author decisions — 06-A2-H segmented contacts and independent volcanic sources

AUTHOR, 2026-12-13:
- Механический отклик: Исследовать условную модель локальных согласованных участков контакта по контрасту кристаллического основания с сохранением массы всех слоёв в равновесии.
- Вулканические источники: Исследовать независимую область измерения до ранжирования и раздельный вклад фактических материалов без категориальных скачков.

Research authorization only, not approval of a polarity law, footprint radius, mixture coefficients or candidate adoption. Preserve all four existing versions, C3 default, Phase 0 packages, approved scales, independent W/subseed, coupled water, measured-suitability-v1 and all admission thresholds. Preserve local material provenance and kinematic-only plate identity. No geography fitting, land-first construction, quotas, arbitrary elevation bonuses or fabricated mass transfers. Unsupported optional operators remain disabled.

## Canonical author decision — dynamic archipelagos and continued 06-A2-I research

AUTHOR, 2026-12-13 — canonical decision superseding the mandatory 30-island rule: continue the integrated research model (option A): retain local contact segments and independent volcanic sources as provisional research approximations and investigate causal mismatch between continental substrate and emergent relief in 06-A2-J. C3 remains the canonical executable generator until candidate adoption is explicitly approved. Prioritize inherited and interconnected submarine tectonic structures, plate environment and faults as causal sources of archipelago formation. Approximately 30 emergent islands is a recommended reference, not a minimum, quota or mandatory single-network capacity. Island count must be able to vary dynamically with island-count and archipelago-area parameters through causal generation. Do not force bodies, delete excess islands or fit geometry to a target count. Distinguish all emergent island bodies from landfall-eligible bodies and connected transport capacity. Independent origins remain possible; proximity alone is not ancestry. Other approved thresholds and technical stop rules remain unchanged unless separately authorized.

Canonical design takes effect now; executable C3 admission remains historical until a versioned implementation is verified. Preserve historical generation/export hashes and old admission/retry/checkpoint semantics when explicitly requested; no silent reinterpretation of old checkpoints. The 30-island criterion must not cause rejection in the new policy, directly or indirectly through a disguised count gate. Audit existing archipelago existence, significance, capacity and connectivity checks; preserve independently justified gameplay/access requirements, do not silently waive other thresholds. Report conflicts requiring author decision.

Engineering record, 06-A2-J. [Versioned v2 admission](FOUNDATION_DYNAMIC_ARCHIPELAGO_CONTRACT.md) implements the approved removal of the quota with explicit historical v1 replay. [Experimental J](FOUNDATION_GEOGRAPHIC_MORPHOLOGICAL_INHERITANCE.md) is isolated. The proposed physical intent mappings and any new parent-scale source are unapproved.
