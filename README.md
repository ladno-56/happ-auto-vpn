# 🚀 happ-auto-vpn — авто-группы VPN для Happ / Hiddify

Профиль с **автовыбором серверов**: главный селектор «🚀 VPN», группа
«⚡ Автовыбор» и пострановые url-test группы (🇺🇸 Америка, 🇩🇪 Германия,
🇫🇮 Финляндия …). Каждая группа сама держит самый быстрый рабочий сервер.

## Ссылки для импорта

| Файл | jsDelivr (рекомендуется) | raw GitHub |
| --- | --- | --- |
| **JSON-профиль с группами** | `https://cdn.jsdelivr.net/gh/ladno-56/happ-auto-vpn@main/profile.json` | `https://raw.githubusercontent.com/ladno-56/happ-auto-vpn/main/profile.json` |
| **Clash-версия с группами** | `https://cdn.jsdelivr.net/gh/ladno-56/happ-auto-vpn@main/clash.yaml` | `https://raw.githubusercontent.com/ladno-56/happ-auto-vpn/main/clash.yaml` |
| **Тест: 6 серверов** | `https://cdn.jsdelivr.net/gh/ladno-56/happ-auto-vpn@main/test.txt` | `https://raw.githubusercontent.com/ladno-56/happ-auto-vpn/main/test.txt` |

> 💡 Для Happ важнее **jsDelivr**-вариант: raw.githubusercontent отдаёт
> JSON с заголовком `Content-Type: text/plain`, из-за чего Happ может
> принять профиль за обычный текст и скормить ядру Xray. jsDelivr отдаёт
> честный `application/json`.

**Как добавить:** Happ → «+» → *Добавить профиль по ссылке / из буфера
обмена* → вставить ссылку.

## Как это работает

- Ноды: [0xRadikal/Free-v2ray-Configs](https://github.com/0xRadikal/Free-v2ray-Configs)
  (~8000 публичных VLESS / VMess / Trojan / Shadowsocks / Hysteria2, проверенных
  реальными HTTP-запросами через прокси).
- `build.py` оставляет до 60 нод на страну и строит:
  - **🚀 VPN** — главный селектор;
  - **⚡ Автовыбор** — 150 лучших нод из всех стран, автопереключение по пингу;
  - **пострановые группы** — url-test внутри каждой страны (раз в 3 минуты).
- `profile.json` проверяется настоящим бинарником sing-box при сборке.
- GitHub Actions пересобирает всё **каждые 6 часов**.

## Файлы

| Файл | Назначение |
| --- | --- |
| `profile.json` | sing-box JSON профиль с группами (Hiddify / Happ) |
| `clash.yaml` | Clash/Mihomo версия тех же групп |
| `test.txt` | base64-подписка из 6 share-ссылок для проверки импорта |
| `build.py` | сборщик всех трёх файлов |
| `.github/workflows/build.yml` | авто-пересборка каждые 6 часов |

> ⚠️ Публичные ноды — это «безлимитный щит»: для анонимности считайте их
> публичными. Подходят чтобы смотреть/сёрфить; для чувствительного трафика
> лучше свой сервер.