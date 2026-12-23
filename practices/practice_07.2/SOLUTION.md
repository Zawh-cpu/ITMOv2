# Практика 7.2: обработка Issues, недельный отчёт и autofix

Состояние на 24 декабря 2026: все девять критериев на 16 баллов и согласованный
сверхрезультат выполнены и подтверждены реальными запусками. Weekly Report,
execution **64**, отправил HTML через Gmail. Проверка **65** прочитала именно
это письмо: метка INBOX присутствует, HTML совпадает с результатом Assemble Report.
Доказательства — [gmail-delivery.json](evidence/gmail-delivery.json) и
[скриншот полученного письма в Gmail](evidence/screenshots/gmail-inbox.png).
Refresh token получил и хранит сам n8n; в `.env` копировать его не требуется.

## Сценарии

| Workflow | ID локального n8n | Экспорт |
|---|---|---|
| Issues | XdiabdsHsGN5YDqf | [issues.json](workflows/issues.json) |
| Classifier | 1Rif591H52zlDkng | [classifier.json](workflows/classifier.json) |
| Weekly Report | 5SAHXCWNajjAKl49 | [weekly.json](workflows/weekly.json) |
| Autofix | 5YsDaOt3DD4TXNqr | [autofix.json](workflows/autofix.json) |

Редактор: <http://localhost:5678>. Тот же Docker-стенд, что в практике 7.1,
дополнен сервисом `fix-checker`. Credentials хранятся в n8n; в экспортированных
JSON вместо instance-specific IDs стоят placeholders. Для импорта с привязкой
ID, таблиц и credentials используется provision.

## Issues: критерии 1–3

GitHub Trigger проверяет подпись и принимает события Issues. Normalize Issue
пропускает только `action == opened` в выбранном репозитории и исключает PR.
В Data Table `processed_issues` хранится глобальный issue ID, репозиторий,
номер, автор, тип, confidence, лейбл, ID комментария и execution ID.

Основной workflow вызывает Classifier через Execute Workflow node с ожиданием
результата. В Sub-workflow Execute Workflow Trigger принимает вход; Code node
проверяет title/body и ограничивает их длину. Basic LLM Chain использует
`gpt-4.1-mini`, настоящий Structured Output Parser проверяет JSON Schema:
type — bug/task/feature/unknown, confidence — число от 0 до 1.

Switch имеет четыре ветки. При confidence < 0.8 или неизвестном типе результат
идёт в unknown и получает `needs-triage`. Эта ветка не вызывает GitHub Comments API.
Для определённых типов публикуется короткий ответ. Для неассоциированных авторов
в ответ включается приветствие и ссылка на CONTRIBUTING.md; это не является
доказательством, что пользователь открыл свой первый Issue в жизни.

Реальные примеры:

| Тип | Issue | Confidence | Результат |
|---|---|---:|---|
| bug | [#2](https://github.com/Zawh-cpu/test_avito_repo/issues/2) | 0.97 | bug, один комментарий |
| task | [#3](https://github.com/Zawh-cpu/test_avito_repo/issues/3) | 0.95 | task, один комментарий |
| feature | [#4](https://github.com/Zawh-cpu/test_avito_repo/issues/4) | 0.96 | feature, один комментарий |
| unknown | [#5](https://github.com/Zawh-cpu/test_avito_repo/issues/5) | 0.50 | needs-triage, ноль комментариев |

Репозиторий приватный: ревьюверу понадобится доступ.

Дедупликация проверяется до классификатора. Повторная доставка webhook Issue #10
завершилась в Duplicate Issue Skipped (execution 63), не вызвала классификатор
и не создала второй комментарий. При потере записи таблицы маркер собственного
комментария предотвращает повторный ответ. Запуски production сериализованы
существующим лимитом n8n = 1; параллельные manual executions этим не защищены.

## Недельный отчёт: критерии 4–9

Cron: `0 9 * * MON`, timezone `Europe/Moscow`. Для теста есть Manual Report
и Edit Fields node Manual Report Parameters с явной датой конца периода.
Семидневный интервал задаётся как `[period_start, period_end)` в UTC;
для расписания используется timestamp самого триггера. Это прошедшие семь дней,
а не ISO-неделя с понедельника 00:00. В manual-демонстрации фиксированный конец
периода обеспечивает воспроизводимое сравнение.

Четыре логических запроса к `/search/issues`:

1. `is:issue created:<период>` — созданные Issues.
2. `is:issue closed:<период>` — закрытые Issues.
3. `is:pr created:<период>` — открытые PR.
4. `is:pr merged:<период>` — смёрженные PR.

Каждый запрос имеет пагинацию; ответы с incomplete_results, более 1000 совпадений
или несовпадением числа уникальных items с total_count отклоняются. PR и Issues
разделены явно. Group Statistics строит totals, by_type и by_author по четырём
метрикам. Тип берётся из лейблов; needs-triage имеет приоритет unknown.

Data Table `weekly_reports` содержит точные границы периода, уникальный ключ,
JSON группировок, source real/simulated, AI-аннотацию и информацию об отправке.
Предыдущий ключ вычисляется сдвигом ровно на семь дней. Отсутствие снимка
не считается нулевой неделей: Δ в таком случае unavailable. Разность вычисляется
и для групп/авторов, которых больше нет в текущей неделе.

Для проверки добавлена явно обозначенная simulated предыдущая неделя.
Она видна в таблице, в HTML-письме и в AI-комментарии. Это тестовая запись,
разрешённая условиями, а не выдуманная статистика реального репозитория.
Ручные пробные запуски создали также несколько снимков близких периодов;
все имеют точные даты и сохраняют историю разработки.

Basic LLM Chain генерирует только аннотацию по stats и Δ; числа вычисляет код.
HTML экранирует имена и текст модели, содержит итоги, группировки, Δ и блок
«AI-комментарий недели». [HTML-preview](evidence/report-preview.html) получен
из реально выполненной ноды. Полученное через Gmail содержимое отдельно сохранено
в [gmail-received.html](evidence/gmail-received.html).

Gmail подключён штатным OAuth2. Execution **64** завершился в Mark Report Sent:
сохранены sent_at и message_id `1a2a51f4e7935a7a`. Расписание активно.
Вспомогательный ручной workflow Gmail Receipt Verification (execution **65**)
читает только точный ID отправленного отчёта, проверяет INBOX и совпадение HTML.
[Скриншот интерфейса Gmail](evidence/screenshots/gmail-inbox.png) предоставлен
пользователем и сохранён без изменений: видны тема отчёта, метка «Входящие»,
период, таблицы с Δ и AI-комментарий недели. Он подтверждает получение письма
для сдачи. [Дополнительный скриншот содержимого](evidence/screenshots/gmail-received.png)
снят с HTML, прочитанного Gmail node, и подписан как результат API.
Исторические ошибки Gmail Setup Required сохранены; до OAuth они честно
останавливали отправку. [Инструкция подключения нового стенда](GMAIL_SETUP.md).

## Сверхрезультат: от баг-репорта до main

Пользователь явно разрешил автоматическое исправление и merge в тестовом repo.
Для запуска требуется Issue от владельца с лейблом `ai-autofix`, успешно
классифицированный как bug. Сценарий работает с одним учебным файлом
`support_demo/pricing.py`; он не заявляется универсальным агентом для любого проекта.
Лейбл ai-autofix указывается при создании Issue: обработчик фильтрует opened,
а позднее добавление лейбла само по себе запуск не создаёт.

1. Воспроизвести баг восемью детерминированными тестами.
2. Basic LLM Chain генерирует исправленную функцию по исходнику и баг-репорту.
3. Проверить синтаксис и те же тесты сервисом fix-checker.
4. Создать ветку `ai-fix/issue-N`, commit и PR через GitHub API.
5. Отдельным модельным вызовом провести review, опубликовать результат в PR.
6. Merge возможен только при approved=true, пустом serious_findings и тестах 8/8;
   GitHub получает ожидаемый head SHA, защищающий от смены кода перед merge.
7. Прочитать файл из main, повторить тесты и записать результат в fixed_issues.

Чистый полный запуск: [Issue #8](https://github.com/Zawh-cpu/test_avito_repo/issues/8)
→ [PR #9](https://github.com/Zawh-cpu/test_avito_repo/pull/9) → merge в main.
Execution **51** выполнил генерацию, ветку, commit, PR, review, merge и финальные
тесты без ручных промежуточных действий. Восемь тестов прошли до merge и в main.
Issue закрылся автоматически по Closes #8. В fixed_issues сохранён merge SHA.

Первый кейс [Issue #6](https://github.com/Zawh-cpu/test_avito_repo/issues/6)
→ [PR #7](https://github.com/Zawh-cpu/test_avito_repo/pull/7) проверял восстановление
после прерванного запуска. Во время разработки исправлена передача base64
из Code node в HTTP Request. Два реальных отказа review не привели к merge:
gpt-4o-mini сначала сочла замечанием уже исправленный старый баг, затем выдала
неподтверждённое замечание о валидации. После уточнения prompt для новой версии
и перехода review на отдельный вызов gpt-4.1-mini независимая проверка одобрила
код; execution 42 завершил существующий PR. Решение approved не подменялось.
История отказов и публикаций сохранена.

Writer и reviewer по умолчанию используют gpt-4.1-mini отдельными вызовами,
без общей памяти. Модель reviewer можно задать AUTOFIX_REVIEW_MODEL, но только
из allowlist. Это проверка вторым вызовом, а не гарантия отсутствия ошибок LLM.

Fix-checker — Docker-контейнер без credentials и host mounts, с read-only FS,
ограничениями CPU/memory/PIDs и без Linux capabilities. Каждая проверка запускает
отдельный Python-процесс с timeout и AST allowlist. Разрешена одна чистая функция,
арифметика, условия, return и несколько чистых builtins. Imports, атрибуты,
циклы, классы, произвольные вызовы запрещены. Тесты и AST-политика проверены
отдельно. Это ограниченный учебный исполнитель, а не общий Python sandbox.

## Воспроизведение

```bash
make -C infrastructure up
make -C infrastructure provision72
make step72
make -C practices/practice_07.2 demo
python3 practices/practice_07.2/scripts/check_dedup.py
make -C practices/practice_07.2 seed-previous
make -C practices/practice_07.2 report
make -C practices/practice_07.2 collect
# После успешного отчёта: ID конкретного нового execution вместо 64
python3 practices/practice_07.2/scripts/verify_gmail.py 64
```

Отправка требует подключённой Gmail credential и REPORT_EMAIL_TO. Для первой подготовки
автоисправления есть scripts/demo_autofix.py; флаг --rounding-case добавляет
второй явно учебный баг для чистого end-to-end теста. Скрипты сохраняют ID
созданных примеров и не создают их повторно. В репозитории уже оба кейса исправлены.

Опциональные скриншоты: Playwright из requirements-evidence.txt практики 7.1,
`scripts/capture.py`; нестандартный Chromium задаётся CHROMIUM_EXECUTABLE.
Для обновления только отчёта и таблиц используйте `scripts/capture.py --reports-only`.
Экспорт `workflows/receipt-check.json` — дополнительная ручная проверка полученного
письма; он не запускается по расписанию и не обращается к модели.

## Ограничения

- Для переноса состояния нужны PostgreSQL/n8n volumes и прежний encryption key;
  один JSON credentials и таблицы не переносит.
- Self-hosted n8n/Gmail OAuth на сервере требует корректного callback URL.
- Для нового ручного периода уберите P72_DEMO_REPORT_END из .env.local или
  измените Manual Report Parameters; production cron использует своё время.
- Приветственная ветка first-time автора проверена логикой, но тестовые Issues
  открыты владельцем, поэтому реальный запуск приветствия новичка не заявляется.
- Возобновляется существующий открытый PR; разошедшаяся ветка не перезаписывается.
  Для сбоев после merge до записи fixed_issues нужна дополнительная сверка
  состояния GitHub. Это известное ограничение, не часть продемонстрированного
  непрерывного запуска 51.
