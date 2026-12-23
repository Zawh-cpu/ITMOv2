# Инфраструктура практики 7.1

Рабочий Docker Compose стенд для практики 7.1. Требования: Docker Engine,
Compose v2+ и Python 3 (для настройки, без сторонних библиотек).

Эта папка находится в корне репозитория и предназначена для локального запуска
и последующего переноса на сервер.

## Состав

| Компонент | Назначение |
|---|---|
| n8n | Workflow AI-review, Data Table и история Executions |
| PostgreSQL | Постоянное хранилище данных n8n |
| n8n runners | Изолированное выполнение Code nodes |
| Caddy, серверный режим | HTTPS и reverse proxy к n8n |

Версии: n8n и runners `3.7.5`, PostgreSQL `17.7-alpine`, Caddy `2.11.9-alpine`,
cloudflared `2026.12.2`. GitHub и OpenAI — внешние API, токены хранятся в
зашифрованных n8n Credentials. Astra запрещена; разрешены только
`gpt-4.1-mini` и `gpt-4o-mini`, автоматического fallback нет.

## Локальный запуск

В корневом `.env` задайте `OPENAI_API_TOKEN`, `GITHUB_REPOSITORY_LINK` и
`GITHUB_REPOSITORY_TOKEN`. Пример остальных параметров: [.env.example](.env.example).
GitHub-токену нужны права чтения содержимого репозитория, записи pull requests,
управления webhook; для создания учебных веток — записи contents. Владелец
токена должен иметь admin-доступ для регистрации webhook штатной GitHub Trigger.

```bash
cd infrastructure
make up
make provision
make tunnel
make activate
make status
```

`make up` сохраняет новые случайные секреты в `.env.local` с правами `0600`.
Повторный запуск сохраняет прежние значения. Не удаляйте этот файл при
перезапуске: в нём находятся пароль БД, ключ шифрования n8n, токен runners
и пароль владельца n8n. Репозиторий игнорирует `.env`, `.env.local`, `.state.json`
и резервные копии.

Редактор: <http://localhost:5678>. Логин — `N8N_OWNER_EMAIL`, пароль —
`N8N_OWNER_PASSWORD` из `.env.local`. Сами значения в документацию не копируются.

`make provision` создаёт владельца на новой инсталляции, две credentials,
настоящую Data Table `reviewed_prs` и workflow. На повторном запуске обновляет
существующие объекты; данные таблицы сохраняются. Используется editor REST API
зафиксированной версии n8n; при обновлении образа совместимость надо проверить.

`make tunnel` запускает временный HTTPS-туннель и настраивает публичный адрес.
После смены адреса выполните `make activate`: при необходимости он пересоздаст
GitHub webhook. Quick Tunnel предназначен для локальной демонстрации;
после перезапуска туннеля адрес может измениться.

Workflow подписывается на `pull_request` и `issue_comment`. GitHub Trigger
генерирует secret и проверяет подписи входящих запросов. Адрес production
webhook и его deliveries видны в настройках webhook тестового репозитория.

Порт PostgreSQL и broker runners наружу не опубликованы; порт n8n доступен
на loopback. У production executions установлен лимит одновременности 1:
это обеспечивает последовательность проверки таблицы и публикации.
Не запускайте вручную параллельные исполнения и не добавляйте второй экземпляр
n8n с тем же workflow без отдельной распределённой блокировки.

## Сервер

Укажите в корневом `.env` реальные `N8N_DOMAIN` и `ACME_EMAIL`. DNS A/AAAA
должен вести на сервер; порты 80/443 должны быть доступны извне. Старый экземпляр
стенда остановите перед активацией нового, чтобы один репозиторий не обслуживали
два независимых исполнителя.

```bash
cd infrastructure
make server
# После получения сертификата и доступности https://<ваш-домен>:
make activate
```

`make server` выключает локальный tunnel, включает Caddy и записывает
`N8N_PUBLIC_URL=https://<домен>/`, `N8N_PROXY_HOPS=1`, `N8N_SECURE_COOKIE=true`.
В этом режиме provision обращается к n8n по HTTPS. Для доступа к БД сохраняются
те же volumes. HTTPS с настоящим доменом необходимо проверить на вашем сервере:
локально проверена валидность Caddy-конфигурации, сертификат для пользовательского
домена не выпускался.

При переносе только кода выполните команды выше: будет новая пустая инсталляция.
Для переноса таблицы, credentials и истории нужен backup/restore.

## Резервное копирование и восстановление

```bash
make backup
```

Скрипт на время останавливает n8n/runners, делает согласованный `pg_dump` и
архив volume n8n, сохраняет корневой `.env`, `.env.local` и локальные ID объектов,
затем запускает сервисы обратно. Каталог `backups/<UTC-время>/` имеет приватные
права и содержит секреты. Переносите его защищённым способом вне Git.

Восстановление выполнять на **новом стенде** с пустыми volumes. Старый остановить.
Скопируйте `root.env` в корневой `.env`, `infra.env.local` в `.env.local`,
`state.json` в `.state.json`; выставьте файлам права `0600`.
Далее из `infrastructure/` (замените путь к backup):

```bash
docker compose --env-file ../.env --env-file .env.local up -d --wait postgres
docker compose --env-file ../.env --env-file .env.local exec -T postgres \
  pg_restore -U n8n -d n8n --clean --if-exists < backups/DATE/postgres.dump
docker compose --env-file ../.env --env-file .env.local run --rm --no-deps -T \
  --entrypoint tar n8n -C /home/node/.n8n -xzf - < backups/DATE/n8n-data.tgz
```

После восстановления задайте серверный домен, выполните `make server`, затем
`make activate`. Дешифрование credentials требует прежнего `N8N_ENCRYPTION_KEY`.
Не используйте `down -v` при обычной остановке — этот флаг удаляет состояние.

## Проверки и управление

```bash
make test       # 9 проверок core через Node внутри Docker; токены не нужны
make config     # проверка Compose без печати секретов
make logs
make status
make down       # volumes остаются
```

Готовность n8n: <http://localhost:5678/healthz/readiness> в локальном режиме.
`make up`/`make server` ожидают готовности сервисов; runners дополнительно видны
в логах n8n как зарегистрированные Python/JS task runners.

Разбор решения, демонстрация и доказательства: [SOLUTION.md](../practices/practice_07.1/SOLUTION.md).

План и журнал находятся в [moves.md](../moves.md).
Пояснения для защиты — в [keypoints.md](../keypoints.md).

## Практика 7.2

Тот же стенд поддерживает Issues, классификатор, недельный отчёт и autofix.
`make up` также собирает `fix-checker`: небольшой Python-контейнер для восьми
детерминированных проверок одной учебной функции. Он не имеет credentials
или host mounts; порт доступен только внутри Docker-сети.

```bash
make provision72
make test72
make report72
```

Для Gmail нужны OAuth Client ID/Secret, одноразовый вход через форму n8n и
REPORT_EMAIL_TO в корневом `.env`. Refresh token получает и хранит сам n8n;
вручную добавлять его в `.env` при таком подключении не требуется.
Поддерживаются GMAIL_CLIENT_ID/GMAIL_CLIENT_SECRET и алиасы
GOOGLE_OAUTH_CLIENT_ID/GOOGLE_OAUTH_CLIENT_SECRET. Google API key не подходит.
[Пошаговое подключение](../practices/practice_07.2/GMAIL_SETUP.md).
До подключения почты weekly workflow хранит реальные результаты и явно
останавливается перед отправкой; его cron не активируется.

Локальные ID объектов — в `.practice72-state.json`, reusable auth cookie jar —
в `.n8n.session.json`. Оба файла приватные и игнорируются Git. Cookie jar
не нужен при переносе: на новом адресе provision авторизуется заново.
Backup включает `.practice72-state.json` (в архиве practice72-state.json);
при восстановлении его нужно вернуть в инфраструктурную папку с правами 0600.

Все модельные узлы ограничены прежним allowlist, Astra запрещена.
Полное описание и статус реальных проверок: [SOLUTION.md](../practices/practice_07.2/SOLUTION.md).

`make gmail` создаёт или открывает подготовленную Gmail OAuth2 credential.
Client ID и Client Secret можно ввести прямо в n8n, затем один раз нажать
Sign in with Google. Refresh token получает и хранит сам n8n. Пустая credential
не включает отправку и cron; provision проверяет наличие OAuth-подключения.

`N8N_EDITOR_URL` позволяет использовать localhost для локального OAuth callback,
а `N8N_PUBLIC_URL` — отдельный публичный адрес GitHub webhooks. Скрипт tunnel
настраивает эту пару, server — оба адреса на домен сервера.
