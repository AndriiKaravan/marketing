---
id: 2026-12-10-duval-offline-sync
date: 2026-12-10
product: duval
source: mainprojectmanagement/marketing/drafts/2026-11-25-duval-1-1-0-offline-sync.md; tasks/duval_backend/2026-11-23-orgs-realtime-changes.md
facts-checked: 2026-12-02 — номер версії прибрано (у сторах 1.1.2); «7 секунд» з чернетки прибрано — у задачі цього числа немає
schedule: linkedin_en 2026-12-10 10:00; linkedin_ua 2026-12-11 10:00 (технічний пост — лише LinkedIn)
linkedin_en_images: [images/en_01.png]
linkedin_ua_images: [images/ua_01.png]
approved: 2026-12-03 owner via hub 2026-12-10-duval-offline-sync sha:6d40f2f0cde1
---

## LinkedIn EN

Elevators are where mobile signal disappears, so the warehouse in Grain Calculator works offline first.

How it works:
1. Every waybill is saved to a database on the phone first. Nobody waits for the network.
2. Changes go to the server in batches as soon as there is a connection, with a cursor, so nothing is sent twice.
3. When one device writes, the server sends the other devices of the same organization a small WebSocket signal that there are changes. The signal carries no data, it only tells them to sync.
4. If the socket is down, the app still syncs when a screen opens or on pull-to-refresh.

We tested it with a phone in airplane mode: a waybill created and posted offline, the network back on, and the second device picked up the change.

The socket module comes from our own shared server library, reused across two backends.

iOS: https://apps.apple.com/app/id6504358520
Android: https://play.google.com/store/apps/details?id=com.amlltd.duval&referrer=utm_source%3Dlinkedin%26utm_medium%3Dsocial%26utm_campaign%3D2026-12-10-duval-offline-sync

We build multiplatform apps for every platform, websites with service and device integrations, and custom devices for any need. Have a project in mind? https://karavanstudio.dev/en/hire-me.html?utm_source=linkedin&utm_medium=social&utm_campaign=2026-12-10-duval-offline-sync

#AgTech #OfflineFirst #AppDevelopment

## LinkedIn UA

На елеваторах зв'язок зазвичай зникає, тому склад у Grain Calculator працює спершу без мережі.

Як це влаштовано:
1. Кожна ТТН спершу зберігається в базі на телефоні. Ніхто не чекає мережу.
2. Зміни йдуть на сервер пакетами, щойно з'являється зв'язок, з курсором, тож нічого не відправляється двічі.
3. Коли один пристрій записує зміни, сервер надсилає іншим пристроям організації маленький сигнал через WebSocket, що є зміни. Даних у сигналі немає, він лише каже синхронізуватися.
4. Якщо сокет недоступний, застосунок синхронізується при відкритті екрана або коли потягнути список униз.

Перевіряли в режимі польоту: ТТН створено й проведено без мережі, мережу увімкнули, і другий пристрій підхопив зміну.

Модуль сокетів узято з нашої спільної серверної бібліотеки, він працює у двох бекендах.

iOS: https://apps.apple.com/app/id6504358520
Android: https://play.google.com/store/apps/details?id=com.amlltd.duval&referrer=utm_source%3Dlinkedin%26utm_medium%3Dsocial%26utm_campaign%3D2026-12-10-duval-offline-sync

Робимо застосунки для всіх платформ, сайти з інтеграцією сервісів і пристроїв, а також пристрої під ваші задачі. Є ідея? https://karavanstudio.dev/hire-me.html?utm_source=linkedin&utm_medium=social&utm_campaign=2026-12-10-duval-offline-sync

#АгроТех #Зерно #Розробка
