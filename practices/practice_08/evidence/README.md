# Доказательства practice_08

## Автоматические проверки

- [client-tests.log](client-tests.log): все 23 клиентских проверки, включая
  взаимодействия, формы, состояния и полный сценарий.
- [client-tests-final.log](client-tests-final.log): финальный повтор через `make step8`.
- [backend-tests.log](backend-tests.log): 150 C# тестов.
- [typecheck.log](typecheck.log): успешная проверка TypeScript.
- [docker-build.log](docker-build.log): production build и здоровые сервисы Compose.
- [npm-audit.json](npm-audit.json): проверка зависимостей.
- [final-audit.json](final-audit.json): ветка, исходные commits, число скриншотов,
  сохранность исходника и проверка отсутствия секретов среди файлов для Git.
- [mutation.json](mutation.json), [сломанное поведение](mutation-broken.log),
  [восстановленное поведение](mutation-restored.log): отсутствие Alert обнаружено тестом.

## Настоящий API и браузер

[browser.json](browser.json) фиксирует подтверждённую запись из GET /api/products,
один POST при повторных действиях во время ожидания, настоящий ответ 409,
успешный retry, клавиатуру, размеры экрана, логистический заказ и JS-ошибки.
В [browser-trace.zip](browser-trace.zip) сохранён Playwright trace с действиями,
сетевыми запросами, DOM snapshots и скриншотами. Для просмотра:

```bash
playwright show-trace practices/practice_08/evidence/browser-trace.zip
```

Trace и скриншоты содержат только учебные данные этого локального приложения;
вход в Google/GitHub, root .env и credentials в них не используются.

| Скриншот | Что подтверждает |
|---|---|
| [01-loading](screenshots/01-loading.png) | Начальная загрузка, реальный GET с тестовой задержкой ответа |
| [02-empty](screenshots/02-empty.png) | Пустой каталог в новой БД первого запуска |
| [03-validation](screenshots/03-validation.png) | Обязательные поля и фокус на ошибке |
| [04-form](screenshots/04-form.png) | Заполненная форма |
| [05-submitting](screenshots/05-submitting.png) | Загрузка и блокировка повторной отправки |
| [06-success](screenshots/06-success.png) | Подтверждённая API карточка и success |
| [07-api-error](screenshots/07-api-error.png) | Настоящий duplicate-SKU 409 и возможность исправления |
| [08-retry-success](screenshots/08-retry-success.png) | Успех после исправления SKU |
| [09-mobile-focus](screenshots/09-mobile-focus.png) | Клавиатурный фокус на мобильной ширине |
| [10-mobile-form](screenshots/10-mobile-form.png) | Форма на 390 px |
| [11-mobile-320-form](screenshots/11-mobile-320-form.png) | Доступность действий на 320 px |
| [12-logistics-map](screenshots/12-logistics-map.png) | Сохранённая карта и реальные данные сети |
| [13-real-order](screenshots/13-real-order.png) | Настоящий заказ из клиентского планшета |

При повторных запусках `02-existing-catalog.png` показывает текущие сохранённые
данные; первый достоверный `02-empty.png` не заменяется фальшивым пустым ответом.
Ответы в browser check настоящие: искусственно задерживается только их доставка
в браузер. Моки успеха/ошибки/пустого ответа используются в Vitest отдельно.

`prototype-*.png` — скриншоты автономного AI-макета, а не доказательство API.
Сам экспорт: [prototype/index.html](../prototype/index.html).
