# 🚀 happ-auto-vpn — авто-группы VPN для Happ Desktop

Подписка в формате **JSON-массива Xray-конфигов** (как у рабочих панельных
подписок): каждый элемент = отдельная группа в Happ, которая сама выбирает
самый быстрый рабочий сервер внутри себя (`burstObservatory` + balancer
`leastPing`, проверка раз в 3 минуты).

Группы: **⚡ Автовыбор (весь мир)** — 100 лучших нод из всех стран, и
**пострановые авто-группы**: 🇺🇸 Америка авто, 🇩🇪 Германия авто,
🇫🇮 Финляндия авто … (до 25 нод на страну).

## Ссылки для импорта

| Файл | jsDelivr (рекомендуется) | raw GitHub |
| --- | --- | --- |
| **Группы с автовыбором (Xray JSON)** | `https://cdn.jsdelivr.net/gh/ladno-56/happ-auto-vpn@main/profile.json` | `https://raw.githubusercontent.com/ladno-56/happ-auto-vpn/main/profile.json` |
| **Clash/Mihomo версия** | `https://cdn.jsdelivr.net/gh/ladno-56/happ-auto-vpn@main/clash.yaml` | `https://raw.githubusercontent.com/ladno-56/happ-auto-vpn/main/clash.yaml` |
| **Тест: 6 серверов (base64)** | `https://cdn.jsdelivr.net/gh/ladno-56/happ-auto-vpn@main/test.txt` | `https://raw.githubusercontent.com/ladno-56/happ-auto-vpn/main/test.txt` |

> 💡 Для Happ важнее **jsDelivr**-вариант: raw.githubusercontent отдаёт
> JSON с заголовком `Content-Type: text/plain`, из-за чего Happ может
> принять профиль за обычный текст. jsDelivr отдаёт честный `application/json`.
> После пуша кэш можно сбросить: `https://purge.jsdelivr.net/gh/ladno-56/happ-auto-vpn@main/profile.json`

**Как добавить:** Happ → «+» → *Добавить профиль по ссылке* → вставить ссылку.

## Как это работает

- Ноды: [0xRadikal/Free-v2ray-Configs](https://github.com/0xRadikal/Free-v2ray-Configs)
  (~8700 публичных VLESS / VMess / Trojan / Shadowsocks / Hysteria2).
- `build.py` конвертирует sing-box-ноды в Xray-outbounds и раскладывает их
  по странам. Hysteria2 отбрасывается (Xray его не знает), plaintext
  VLESS/Trojan без TLS — тоже (запрещены ядром Xray 26.10+ на публичных
  адресах, [PR #6303](https://github.com/XTLS/Xray-core/pull/6303)).
- Каждый элемент `profile.json` — полный Xray-конфиг: inbounds socks:10808 +
  http:10809 (через них Happ ходит в туннель), ноды страны, RU-домены/IP →
  direct, остальное → balancer `leastPing` по всем нодам группы.
- Все 67 элементов прогнаны через **настоящий `xray.exe` из папки Happ**
  (Xray 26.10.31) — 0 ошибок парсинга.
- GitHub Actions пересобирает всё **каждые 6 часов**.

## Файлы

| Файл | Назначение |
| --- | --- |
| `profile.json` | JSON-массив Xray-конфигов = группы с автовыбором (Happ Desktop) |
| `clash.yaml` | Clash/Mihomo версия тех же групп (url-test) |
| `test.txt` | base64-подписка из 6 share-ссылок для проверки импорта |
| `build.py` | сборщик всех трёх файлов |
| `.github/workflows/build.yml` | авто-пересборка каждые 6 часов |

> ⚠️ Публичные ноды — это «безлимитный щит»: для анонимности считайте их
> публичными. Подходят чтобы смотреть/сёрфить; для чувствительного трафика
> лучше свой сервер.