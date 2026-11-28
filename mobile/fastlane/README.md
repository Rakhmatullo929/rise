# Выкладка приложения

Команды запускаются из папки `mobile` после `bundle install`.

| Команда | Что делает |
| --- | --- |
| `npm run release:ios` | Собирает iOS-приложение и загружает в TestFlight |
| `npm run release:android` | Собирает AAB и загружает во внутренний трек Google Play (черновиком) |

## Что нужно один раз

**iOS** — аккаунт Apple Developer магазина (99 $ в год):

- `ASC_KEY_ID`, `ASC_ISSUER_ID`, `ASC_KEY_CONTENT` — ключ App Store Connect API (файл .p8 в base64).
- Сертификат и профиль: либо Xcode с автоматической подписью и Team ID, либо `fastlane match` — тогда `MATCH_GIT_URL` и `MATCH_PASSWORD`.
- В App Store Connect создать приложение с идентификатором `luxury.rise.app`, включить Sign in with Apple и Associated Domains.

**Android** — аккаунт Google Play Console (25 $ один раз):

- Ключ выкладки: `RISE_UPLOAD_STORE_FILE`, `RISE_UPLOAD_STORE_PASSWORD`, `RISE_UPLOAD_KEY_ALIAS`, `RISE_UPLOAD_KEY_PASSWORD`.
- `PLAY_SERVICE_ACCOUNT_JSON` — JSON сервисного аккаунта с доступом к приложению.
- Первую сборку Google Play требует загрузить вручную через консоль — дальше работает команда.

SHA-256 ключа подписи из Play Console указывается в `ANDROID_CERT_SHA256` на сайте — по нему Android открывает ссылки rise.luxury в приложении.
