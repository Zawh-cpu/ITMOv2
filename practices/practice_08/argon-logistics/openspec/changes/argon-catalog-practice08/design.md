# Решения реализации

- Каталог — основной экран и ограниченный пользовательский сценарий для practice_08.
  Существующие карта/планшет/заказы сохраняются и проверяются отдельным smoke flow.
- C# API остаётся источником истины; Next Route Handler проксирует запросы.
  Клиентские типы соответствуют Dtos.cs и не реализуют DeliveryPlanner повторно.
- Material UI переиспользуется через существующие обёртки Button/Dialog и напрямую
  для полей, карточек, alerts и skeletons. Тема сохраняет направление MD3 Argon.
- SSR styles собирает AppRouterCacheProvider. CSS layers не включаются из-за
  взаимодействия с прежними глобальными reset-правилами.
- Форма использует синхронный useRef-lock; React state отражает busy в UI.
  При успехе сохраняется подтверждённый DTO; последующее чтение каталога
  не является поводом повторять уже завершённый POST.
- MUI Dialog управляет фокусом; required/maxlength и локальная валидация
  соответствуют backend. Неуспех сохраняет введённые данные для исправления/retry.
- MSW fixtures применяются только в Vitest. Playwright демонстрирует настоящий
  backend, включая реальную ошибку уникальности SKU и отдельный заказ.
- API/web размещаются в отдельном проекте Docker Compose с persistent volume;
  root .env с токенами и n8n этому проекту не нужны.
- Runtime/prototype/test evidence отделены и подписаны; mutation test подтверждает
  чувствительность проверки к удалению error rendering.

Проверка: 23 client tests, 150 backend tests, typecheck, production build,
real browser screenshots/trace. Исходный прототип уточнён по визуальному ревью.
Архивация change выполняется после приёмки пользователем.
