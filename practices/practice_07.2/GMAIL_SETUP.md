# Gmail OAuth2 для self-hosted n8n

Google API key (`AIza…`) идентифицирует Google Cloud проект, но не разрешает
отправку писем от пользователя. Для Gmail node нужен пользовательский OAuth2.
Не присылайте Client Secret, access/refresh tokens в чат и не добавляйте их в Git.

## Предпочтительный вариант: n8n получает refresh token сам

Форма уже подготовлена: [Practice 7.2 Gmail](http://localhost:5678/projects/IHEmGcDbwVh54oFY/credentials/qxmLwIsshOulfuJ8).
В новой инсталляции её создаёт `make -C infrastructure gmail`; этот же вызов
заполнит Client ID/Secret из `.env`, если они уже добавлены. Существующую
подключённую credential скрипт не перезаписывает.

1. В Google Cloud включите Gmail API, настройте OAuth consent screen и добавьте
   свой аккаунт в Test users, если приложение в режиме External / Testing.
2. Создайте OAuth Client типа Web application и добавьте **OAuth Redirect URL**,
   который показывает форма n8n. Для текущего локального стенда это точно:

   ```text
   http://localhost:5678/rest/oauth2-credential/callback
   ```

3. В форме `Practice 7.2 Gmail` введите Client ID и Client Secret.
   Альтернатива — добавить только GMAIL_CLIENT_ID/GMAIL_CLIENT_SECRET в `.env`
   и выполнить `make -C infrastructure gmail`.
   Имена GOOGLE_OAUTH_CLIENT_ID/GOOGLE_OAUTH_CLIENT_SECRET также поддерживаются;
   переименовывать существующие параметры не требуется.
4. Нажмите **Sign in with Google**, выберите свой аккаунт и подтвердите доступ.
   n8n сам обменяет authorization code и сохранит refresh token в зашифрованных
   credentials. Копировать refresh token в `.env` при этом не требуется.
5. Добавьте REPORT_EMAIL_TO в корневой `.env` и выполните
   `make -C infrastructure provision72`, затем `make -C infrastructure report72`.

Форма запрашивает gmail.send и gmail.readonly: отправка и проверка полученного
отчёта. Пустая форма не считается подключением и не включает weekly cron.
Автоматический callback требует одноразового входа и согласия пользователя Google.

Текущий стенд подключён: отправка подтверждена execution 64, получение — 65.
После нового успешного отчёта можно выполнить из корня проекта:

```bash
python3 practices/practice_07.2/scripts/verify_gmail.py <execution-id>
```

Ручная проверка читает только точный ID этого письма, не меняет статус прочтения,
не использует модель и сохраняет доказательство INBOX/совпадения HTML.

Для локального OAuth отдельно задан `N8N_EDITOR_URL=http://localhost:5678/`;
`N8N_PUBLIC_URL` остаётся адресом GitHub webhooks через tunnel. В серверном режиме
`make server` ставит оба адреса на HTTPS-домен сервера; новый callback необходимо
зарегистрировать в Google Cloud. Актуальный URL всегда берите из формы credential.

## Альтернатива: OAuth Playground и .env

1. В Google Cloud Console выберите проект и включите **Gmail API**.
2. Настройте **Google Auth Platform / OAuth consent screen**. Для приложения
   в режиме Testing добавьте свой Google-аккаунт в Test users.
3. Создайте OAuth Client ID типа **Web application**. Разрешённые redirect URI:
   `https://developers.google.com/oauthplayground` и, для подключения через UI n8n,
   `http://localhost:5678/rest/oauth2-credential/callback`.
4. Откройте [OAuth 2.0 Playground](https://developers.google.com/oauthplayground).
   В настройках включите **Use your own OAuth credentials**, введите свой Client ID
   и Client Secret. Запросите offline-доступ.
5. Выберите scopes `https://www.googleapis.com/auth/gmail.send` и
   `https://www.googleapis.com/auth/gmail.readonly`. Второй нужен для проверки
   реально полученного письма/доказательств, первый — для отправки.
6. Нажмите Authorize APIs, войдите в Google и подтвердите доступ.
7. Exchange authorization code for tokens. Сохраните refresh token в локальном
   корневом `.env` вместе с Client ID/Secret и адресом получателя:

```dotenv
GMAIL_CLIENT_ID=your-client-id.apps.googleusercontent.com
GMAIL_CLIENT_SECRET=your-client-secret
GMAIL_REFRESH_TOKEN=your-refresh-token
REPORT_EMAIL_TO=your-address@gmail.com
```

Для демонстрации удобно отправить отчёт самому себе: тогда его можно проверить
через тот же Gmail-доступ. После сохранения:

```bash
make -C infrastructure provision72
make -C practices/practice_07.2 report
```

Provision проверит refresh, сохранит credentials в зашифрованном хранилище n8n,
включит Gmail node и активирует понедельничный cron. До этого создаются реальные
данные/HTML, но отправка не считается выполненной.

## Вариант через интерфейс n8n

Создайте credential **Gmail OAuth2 API** с названием `Practice 7.2 Gmail`,
укажите Client ID/Secret и подключите аккаунт кнопкой Sign in with Google.
Используйте callback, который показывает n8n; для серверного адреса он будет
`https://<ваш-домен>/rest/oauth2-credential/callback` и должен быть зарегистрирован
в Google Cloud. В `.env` всё равно нужен `REPORT_EMAIL_TO`.

Обычный пароль Google и пароль приложения не подходят для штатной Gmail node.
Токены Testing-приложений могут иметь ограниченный срок refresh; перед переносом
проверьте режим OAuth-приложения и состояние credentials.

Документация: [n8n Google OAuth2](https://docs.n8n.io/integrations/builtin/credentials/google/oauth-single-service/),
[Google OAuth Playground](https://developers.google.com/oauthplayground).
