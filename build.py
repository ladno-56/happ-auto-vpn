# -*- coding: utf-8 -*-
"""
Собирает Hiddify/Happ-профиль (sing-box JSON) с авто-группами по странам.

Источник нод: 0xRadikal/Free-v2ray-Configs (all/singbox.json, ~8000 проверенных
VLESS/VMess/Trojan/SS/Hysteria2 нод с тегами "US 🇺🇸 | ...").

Результат — profile.json:
  • «🚀 VPN»            — главный селектор (его использует Happ)
  • «⚡ Автовыбор»       — url-test по всем странам, сам берёт самый быстрый
  • «🇺🇸 Америка», «🇩🇪 Германия», ... — url-test группы по странам

Запуск:  python build.py   (нужен только интернет, без зависимостей)
"""

import json
import re
import sys
import urllib.request

SOURCE_URL = (
    "https://raw.githubusercontent.com/0xRadikal/"
    "Free-v2ray-Configs/main/all/singbox.json"
)
OUT_FILE = "profile.json"

NODE_TYPES = {"vless", "vmess", "trojan", "shadowsocks", "hysteria2", "tuic", "anytls"}

# Сколько нод максимум держать в одной страновой группе
CAP_PER_COUNTRY = 60
# Страны с меньшим числом нод не получают отдельную группу
MIN_NODES_FOR_GROUP = 6
# Размер группы «⚡ Автовыбор» (ноды берутся по кругу из стран)
AUTO_GROUP_SIZE = 150

COUNTRY_NAMES_RU = {
    "US": "Америка", "DE": "Германия", "GB": "Британия", "NL": "Нидерланды",
    "FR": "Франция", "CA": "Канада", "SG": "Сингапур", "IR": "Иран",
    "SE": "Швеция", "JP": "Япония", "RU": "Россия", "IT": "Италия",
    "CH": "Швейцария", "FI": "Финляндия", "PL": "Польша", "ES": "Испания",
    "BE": "Бельгия", "HK": "Гонконг", "IE": "Ирландия", "TR": "Турция",
    "KR": "Корея", "BR": "Бразилия", "AT": "Австрия", "MX": "Мексика",
    "EE": "Эстония", "KZ": "Казахстан", "LV": "Латвия", "IL": "Израиль",
    "RS": "Сербия", "BG": "Болгария", "IN": "Индия", "TW": "Тайвань",
    "NO": "Норвегия", "RO": "Румыния", "AU": "Австралия", "ID": "Индонезия",
    "CZ": "Чехия", "ZA": "ЮАР", "LT": "Литва", "MD": "Молдова",
    "UA": "Украина", "LU": "Люксембург", "SK": "Словакия", "NZ": "Новая Зеландия",
    "AE": "ОАЭ", "LK": "Шри-Ланка", "IS": "Исландия", "PT": "Португалия",
    "NG": "Нигерия", "MY": "Малайзия", "TM": "Туркменистан", "PH": "Филиппины",
    "HR": "Хорватия", "EG": "Египет", "AL": "Албания", "TH": "Таиланд",
    "CO": "Колумбия", "VN": "Вьетнам", "TJ": "Таджикистан", "NP": "Непал",
    "KH": "Камбоджа", "HU": "Венгрия", "DK": "Дания", "GR": "Греция",
    "AR": "Аргентина", "CN": "Китай", "PE": "Перу", "ME": "Черногория",
    "PR": "Пуэрто-Рико", "NE": "Нигер", "BY": "Беларусь", "SA": "Сауд. Аравия",
    "BZ": "Белиз", "UZ": "Узбекистан", "CR": "Коста-Рика", "VI": "Виргинские о.",
    "BH": "Бахрейн", "CY": "Кипр", "OM": "Оман", "CL": "Чили", "MK": "Македония",
    "BA": "Босния", "KG": "Кыргызстан", "CW": "Кюрасао", "MM": "Мьянма",
}

TAG_RE = re.compile(r"^([A-Z]{2})\s")


def flag(code: str) -> str:
    return "".join(chr(0x1F1E6 + ord(c) - 65) for c in code)


def fetch_source() -> dict:
    req = urllib.request.Request(SOURCE_URL, headers={"User-Agent": "happ-vpn-builder/1.0"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main() -> None:
    cfg = fetch_source()
    outbounds = cfg["outbounds"]

    nodes_by_country: dict[str, list] = {}
    for ob in outbounds:
        if ob.get("type") not in NODE_TYPES:
            continue
        tag = ob.get("tag", "")
        m = TAG_RE.match(tag)
        if m:
            cc = m.group(1)
        elif tag.startswith("Global"):
            cc = "GLOBAL"
        else:
            cc = "OTHER"
        nodes_by_country.setdefault(cc, []).append(ob)

    # --- собираем группы -------------------------------------------------
    country_groups = []   # (tag, [node tags])
    for cc, nodes in sorted(nodes_by_country.items(), key=lambda x: -len(x[1])):
        if cc == "OTHER":
            continue
        capped = nodes[:CAP_PER_COUNTRY]
        if cc == "GLOBAL":
            label = "🌐 Глобальные"
        else:
            name = COUNTRY_NAMES_RU.get(cc, cc)
            label = f"{flag(cc)} {name}"
        if len(capped) < MIN_NODES_FOR_GROUP and cc != "GLOBAL":
            continue
        country_groups.append((label, [n["tag"] for n in capped]))

    # --- «⚡ Автовыбор»: по кругу из страновых групп ----------------------
    auto_tags: list[str] = []
    per_country_lists = {label: tags for label, tags in country_groups}
    iters = {label: iter(tags) for label, tags in per_country_lists.items()}
    while len(auto_tags) < AUTO_GROUP_SIZE:
        progressed = False
        for label in list(iters):
            t = next(iters[label], None)
            if t is not None:
                auto_tags.append(t)
                progressed = True
                if len(auto_tags) >= AUTO_GROUP_SIZE:
                    break
        if not progressed:
            break

    selector_tag = "🚀 VPN"
    auto_tag = "⚡ Автовыбор"

    group_outbounds = [
        {"type": "selector", "tag": selector_tag,
         "outbounds": [auto_tag] + [label for label, _ in country_groups],
         "default": auto_tag},
        {"type": "urltest", "tag": auto_tag,
         "outbounds": auto_tags, "interval": "3m", "tolerance": 40},
    ]
    for label, tags in country_groups:
        group_outbounds.append(
            {"type": "urltest", "tag": label, "outbounds": tags,
             "interval": "3m", "tolerance": 40}
        )

    # --- итоговый список outbounds ---------------------------------------
    kept_tags = {t for _, tags in country_groups for t in tags} | set(auto_tags)
    node_outbounds = [ob for ob in outbounds if ob.get("tag") in kept_tags]
    others = [ob for ob in outbounds
              if ob.get("type") not in NODE_TYPES and ob.get("type") != "selector"
              and ob.get("type") != "urltest"]

    cfg["outbounds"] = group_outbounds + others + node_outbounds

    # final-маршрут и правила ведём в главный селектор
    route = cfg.setdefault("route", {})
    valid_tags = {ob.get("tag") for ob in cfg["outbounds"]}
    for r in route.get("rules", []):
        if isinstance(r, dict) and "outbound" in r and r["outbound"] not in valid_tags:
            r["outbound"] = selector_tag
    if route.get("final") not in valid_tags:
        route["final"] = selector_tag

    with open(OUT_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, separators=(",", ":"))

    print(f"nodes kept: {len(node_outbounds)} | country groups: {len(country_groups)} "
          f"| auto group: {len(auto_tags)} | file: {OUT_FILE}")


if __name__ == "__main__":
    sys.exit(main())