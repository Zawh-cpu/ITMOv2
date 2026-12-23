# Доказательства практики 7.2

Все GitHub-объекты и n8n executions настоящие. Репозиторий приватный.
Simulated прошлая неделя отмечена явно. Execution 64 отправил HTML через Gmail;
execution 65 прочитал письмо по точному ID, подтвердил INBOX и совпадение HTML.

| Пункт | Артефакты |
|---|---|
| bug/task/feature | issues.json, processed_issues.json, executions.json |
| confidence < 0.8 | Issue #5, confidence 0.50, needs-triage, ноль комментариев |
| Sub-workflow | classifier.json и реальные executions Classifier |
| Cron и четыре запроса | weekly.json, Report Period и Group Statistics в executions.json |
| По типу и автору | Group Statistics, weekly_reports.json |
| Gmail | Execution 64, gmail-delivery.json, [письмо в интерфейсе Gmail](screenshots/gmail-inbox.png), gmail-received.html, screenshots/07-gmail-node.png |
| Недельные снимки | weekly_reports.json, previous-week-fixture.json, source simulated |
| Δ | Compute Delta в execution 64, выбранная предыдущая запись |
| AI-комментарий | Assemble Report, report-preview.html |
| Дедупликация | dedup.json, execution 63, ID комментария не изменился, классификатор не вызван |
| Сверхрезультат | autofix-result.json, fixed_issues.json, PR #7/#9, execution 51 |

Execution 51 — чистый полный проход writer → tests → commit → PR → review → merge
→ main tests. Execution 42 — завершение ранее созданного PR после отклонений review.
Ошибки разработки не удалены: executions 30/34/39 и их родительские исполнения
сохранены в общей выгрузке с фактическим результатом.

Выгрузка не содержит staticData webhook secret, credentials или cookies.
Скриншоты `screenshots/` сделаны в настоящем n8n, HTML-preview является только
предпросмотром и не подтверждает доставку. Повторный collect обновляет снимок
GitHub и n8n API; отдельные исторические артефакты, например dedup.json,
фиксируют конкретный выполненный тест.

Скриншоты показывают route/classifier/dedup/statistics/Δ/annotation/review/merge,
отправку/чтение Gmail и три Data Table. report-preview.png — результат генерации;
gmail-received.png — HTML реально полученного письма, прочитанный через Gmail node,
с явной подписью источника. **gmail-inbox.png** — исходный скриншот пользователя
из интерфейса Gmail, сохранённый без изменений: тема «GitHub: недельный отчёт
2026-12-23», метка «Входящие», таблицы, Δ и AI-комментарий. Он закрывает требование
скриншота полученного письма. statistics.json содержит выбранный
реальный период, рассчитанный Δ и подтверждённый статус доставки.
gmail-delivery.json содержит IDs, INBOX, результат сравнения HTML и SHA-256;
OAuth tokens не экспортируются. Вспомогательный ручной workflow экспортирован
в workflows/receipt-check.json и оставлен неактивным.
checker-policy.json подтверждает принятие корректного кода и отклонение import.
persistence.json подтверждает восстановление dump в отдельную БД и сохранность
таблиц после перезапуска, включая исходные записи практики 7.1.
gmail-persistence.json подтверждает новый backup после OAuth и сохранность
подключения, расписания и записи отправки после перезапуска n8n.
