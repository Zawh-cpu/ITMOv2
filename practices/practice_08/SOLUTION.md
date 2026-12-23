# Практика 08 — Argon Logistics

Лабораторная выполнена в ветке `practice_08` от обновлённого `origin/main`
(`f1fcdd2`). Проект перенесён из `origin/practice_05` (`ac45814`) в
[`argon-logistics/`](argon-logistics/). Основной сценарий работает с настоящим
C# API, а клиентские тесты отдельно используют HTTP fixtures.

## Сценарий и интерфейс

**Пользователь:** оператор товарного каталога логистической сети.
**Задача:** завести товар, который затем можно разместить на складах и заказать.
**Результат:** API сохраняет товар в SQLite, а каталог показывает его карточку
и уведомление об успешном создании.

Путь: каталог → «Новый товар» → SKU/название/описание → «Создать товар» →
`POST /api/products` → карточка подтверждённого сервером товара.
Обновление страницы сохраняет товар. Клиент не рассчитывает логистику:
планирование, остатки и статусы остаются на C# backend.

- [Интерактивный AI-прототип](prototype/index.html), [описание ревью](prototype/README.md).
- [История AI-инструкций и исправлений](AI_AUDIT.md).
- [Код каталога и формы](argon-logistics/web/src/components/catalog/CatalogView.tsx).
- [Тема Material UI](argon-logistics/web/src/theme.ts), [общие стили](argon-logistics/web/src/app/globals.css).
- [Клиентские тесты](argon-logistics/web/src/components/catalog/CatalogView.test.tsx).

Библиотека — **Material UI 9.6.0**: Button, Dialog, TextField, Card, Alert,
Skeleton и CircularProgress. Основные цвета, типографика, отступы и форма
компонентов заданы централизованно. AppRouterCacheProvider обеспечивает
корректный SSR в Next.js 16.

## Запуск

Всё приложение с API и отдельным persistent volume:

```bash
make -C infrastructure up
```

Открыть <http://localhost:3000>. API доступен локально на
<http://localhost:5281/api/products>. Нужен Docker Engine + Compose;
n8n, OpenAI и Gmail для practice_08 не требуются.
Подробности переноса на сервер — [infrastructure/README.md](../../infrastructure/README.md).

Локальная разработка без Docker: Node.js 22.24+ / npm, .NET SDK с runtime 10:

```bash
cd practices/practice_08/argon-logistics
dotnet run --project src/Argonum.Logistics.Api --launch-profile http
# В другом терминале из того же каталога:
cd web
npm ci
npm run dev
```

`API_URL` по умолчанию `http://localhost:5281`; при Docker используется
внутренний `http://api:8080`. Он читается сервером Next.js и не передаёт
токены в браузер. Секреты для запуска этого проекта не нужны.

## Проверки и реальные доказательства

```bash
make -C practices/practice_08 install
make step8
make -C practices/practice_08 typecheck
make -C practices/practice_08 backend
make -C practices/practice_08 build
make -C practices/practice_08 mutation
```

- **23/23 клиентских проверки:** 18 сценариев каталога/формы и 5 геометрии карты.
- **150/150 backend-тестов** исходного проекта.
- TypeScript и production Docker build проходят.
- `npm audit`: 0 найденных уязвимостей на момент проверки.
- Mutation check: при отключённом выводе ошибки тест падает, после восстановления
  проходит; исходник восстановлен побайтово.
- Реальная браузерная проверка: POST создаёт товар; повтор во время ожидания
  не создаёт второй запрос; дубликат SKU получает настоящий 409; исправление
  и повтор успешны. Есть создание только с клавиатуры и проверка 390/320 px.
- Сохранённая логистика дополнительно проверяется оформлением настоящего заказа
  из планшета; основной сценарий лабораторной — каталог.

Браузерную проверку можно воспроизвести после `make -C infrastructure up`:

```bash
python3 -m venv .venv
.venv/bin/pip install -r practices/practice_08/requirements-evidence.txt
.venv/bin/playwright install chromium
.venv/bin/python practices/practice_08/scripts/browser_check.py
```

Можно задать `ARGON_URL` и `CHROMIUM_EXECUTABLE`. Скрипт создаёт учебные товары
`LAB08-*` и заказ, сохраняет скриншоты и trace. Уже существующие данные не удаляет.
Для воспроизводимого снимка начального пустого каталога используется новая
изолированная БД; при повторном запуске старый снимок пустого состояния сохраняется,
а актуальный непустой каталог снимается отдельно.

В клиентских Vitest-тестах MSW подменяет **HTTP**, а не компоненты/hooks/API-клиент.
Состав полей, коды `product_sku_duplicate` и лимиты 64/200/1000 соответствуют
настоящему API. В браузерной демонстрации подменяется только задержка доставки
ответа для снимка загрузки; тела и статусы ответов возвращает настоящий C# API.

## Матрица оценивания — 12 баллов

| № | Требование | Подтверждение |
|---|---|---|
| 1 · 3 б. | Макет/прототип с AI, сценарий и вклад AI | prototype/index.html, prototype/README.md, AI_AUDIT.md, prototype-*.png |
| 2 · 0,5 б. | Готовая библиотека компонентов | Material UI; ui/index.tsx, CatalogView.tsx, package-lock.json |
| 3 · 0,5 б. | Общие цвета/типографика/отступы | theme.ts, globals.css, desktop/mobile screenshots |
| 4 · 1 б. | Полный сценарий с настоящим API | browser.json, 04-form.png → 06-success.png, C# POST /api/products |
| 5 · 1 б. | Соответствие прототипу | prototype/README.md, prototype-*.png и скриншоты реализации |
| 6 · 1 б. | Подписи, клавиатура и фокус | MUI labels, focus trap, keyboard test, browser.json и mobile-focus.png |
| 7 · 1 б. | Повторный click/Enter не создаёт запрос | useRef lock, тест synchronous resubmission, browser single-create assertion |
| 8 · 1 б. | Отображение и взаимодействия с AI-тестами | CatalogView.test.tsx: input/click/dialog/Tab/Escape/PUT |
| 9 · 1 б. | Валидация и сообщения | required/whitespace/maxlength/duplicate-SKU tests, 03-validation.png, 07-api-error.png |
| 10 · 1 б. | loading/empty/success/error с HTTP fixtures | MSW handlers и соответствующие тесты; клиентские логи |
| 11 · 1 б. | Автотест полного клиентского сценария | test full client flow, keyboard scenario; дополнительный real browser check |

Подробный индекс: [evidence/README.md](evidence/README.md). Логи содержат реальные
результаты; screenshots получены браузером, а не сгенерированы как иллюстрации.

## Что показать на защите

1. Открыть прототип, переключить пять состояний и объяснить изменения после ревью.
2. Открыть приложение, создать товар, обновить страницу и показать сохранённую запись.
3. Ввести пустые поля, затем занятый SKU; показать понятную ошибку и повтор.
4. Показать `useRef` lock до await, busy/disabled и тест двух синхронных submit.
5. Пройти форму с клавиатуры, показать фокус и мобильные скриншоты.
6. Показать MSW fixtures, полный клиентский тест и результаты 23/23.
7. Показать mutation-broken/restored logs: тест реагирует на реальное изменение UI.

## Границы решения

- Это учебная операторская консоль; полноценная пользовательская авторизация
  и серверный HTTPS не являются требованиями practice_08 и отдельно не реализуются.
- Клиентский lock предотвращает повторный submit во время ожидания. Это не
  распределённая идемпотентность между несколькими вкладками; уникальность SKU
  дополнительно проверяет API.
- Старые OpenSpec changes сохранены; новый change `argon-catalog-practice08`
  описывает доработку. Архивация оставлена до пользовательской приёмки.
- Итоговые баллы выставляет проверяющий; матрица связывает каждый критерий
  с исходниками и фактическими доказательствами.
