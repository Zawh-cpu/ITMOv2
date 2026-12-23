# Argon Logistics — Docker-инфраструктура practice_08

Из корня репозитория:

```bash
make -C infrastructure up
make -C infrastructure status
```

- Приложение: <http://localhost:3000>.
- C# API: <http://localhost:5281/api/products> (локальный порт).
- Next.js проксирует `/api/*` в C# API по внутренней сети Docker.
- SQLite хранится в отдельном persistent volume `argon-practice08_argon08-data`.
- Оба сервиса имеют healthcheck и restart policy. Web и API работают
  непривилегированными пользователями, адреса по умолчанию привязаны к localhost.
- n8n и пользовательские модельные токены этой практике не нужны.

Настройки портов — `.env.example`. По необходимости скопируйте его в
`infrastructure/.env` и измените значения; корневой `.env` с токенами не нужен.
Для сервера можно поставить `ARGON_BIND=0.0.0.0` и настроить внешний HTTPS-прокси
перед web:3000. `API_URL=http://api:8080` остаётся внутренним адресом.
Это учебная операторская консоль без аутентификации: при размещении ограничьте
доступ к ней средствами сервера. API напрямую наружу не публикуется.

```bash
make -C infrastructure logs
make -C infrastructure down
```

`down` сохраняет данные. Удалять volume для обычного перезапуска не требуется.
Для переноса на сервер скопируйте репозиторий и том SQLite при остановленном API.
Сервисы этой практики используют проект Compose `argon-practice08`; ранее
поднятая инфраструктура практики 7 работает отдельно.
