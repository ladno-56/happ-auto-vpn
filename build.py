# -*- coding: utf-8 -*-
"""
Собирает три файла для Happ / Hiddify из публичных нод 0xRadikal/Free-v2ray-Configs:

  profile.json — sing-box JSON с группами (для Hiddify и клиентов, понимающих JSON)
  clash.yaml   — Clash/Mihomo конфиг с proxy-groups (авто + страны)
  test.txt     — base64-подписка из ~6 share-ссылок для быстрой проверки

Группы: «🚀 VPN» (главный селектор), «⚡ Автовыбор» (url-test по всем странам)
и пострановые url-test группы (🇺🇸 Америка, 🇩🇪 Германия, ...).

Запуск:  python build.py   (зависимости: только pyyaml)
"""

import base64
import collections
import json
import re
import sys
import urllib.request

import yaml

BASE = "https://raw.githubusercontent.com/0xRadikal/Free-v2ray-Configs/main"
SINGBOX_URL = f"{BASE}/all/singbox.json"
CLASH_URL = f"{BASE}/all/clash.yaml"
CONFIGS_URL = f"{BASE}/all/configs.txt"

NODE_TYPES = {"vless", "vmess", "trojan", "shadowsocks", "hysteria2", "tuic", "anytls"}

CAP_PER_COUNTRY = 60          # максимум нод в одной страновой группе
MIN_NODES_FOR_GROUP = 6       # ниже — страна не получает группу
AUTO_GROUP_SIZE = 150         # размер «⚡ Автовыбор»
TEST_SUB_COUNTRIES = ["DE", "US", "NL", "FI", "FR", "GB"]  # для test.txt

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


def country_label(cc: str) -> str:
    if cc == "GLOBAL":
        return "🌐 Глобальные"
    return f"{flag(cc)} {COUNTRY_NAMES_RU.get(cc, cc)}"


def get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "happ-vpn-builder/1.1"})
    with urllib.request.urlopen(req, timeout=180) as resp:
        return resp.read()


def country_of(tag: str) -> str:
    m = TAG_RE.match(tag or "")
    if m:
        return m.group(1)
    if (tag or "").startswith("Global"):
        return "GLOBAL"
    return "OTHER"


# ---------------------------------------------------------------- profile.json
def build_singbox() -> None:
    cfg = json.loads(get(SINGBOX_URL).decode("utf-8"))
    outbounds = cfg["outbounds"]

    nodes_by_country: dict[str, list] = collections.defaultdict(list)
    for ob in outbounds:
        if ob.get("type") in NODE_TYPES:
            nodes_by_country[country_of(ob.get("tag", ""))].append(ob)

    country_groups: list[tuple[str, list[str]]] = []
    for cc, nodes in sorted(nodes_by_country.items(), key=lambda x: -len(x[1])):
        if cc == "OTHER":
            continue
        capped = [n["tag"] for n in nodes[:CAP_PER_COUNTRY]]
        if len(capped) < MIN_NODES_FOR_GROUP and cc != "GLOBAL":
            continue
        country_groups.append((country_label(cc), capped))

    auto_tags: list[str] = []
    iters = {label: iter(tags) for label, tags in country_groups}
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

    selector_tag, auto_tag = "🚀 VPN", "⚡ Автовыбор"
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

    kept_tags = {t for _, tags in country_groups for t in tags} | set(auto_tags)
    node_outbounds = [ob for ob in outbounds if ob.get("tag") in kept_tags]
    others = [ob for ob in outbounds
              if ob.get("type") not in NODE_TYPES
              and ob.get("type") not in ("selector", "urltest")]
    cfg["outbounds"] = group_outbounds + others + node_outbounds

    route = cfg.setdefault("route", {})
    valid_tags = {ob.get("tag") for ob in cfg["outbounds"]}
    for r in route.get("rules", []):
        if isinstance(r, dict) and "outbound" in r and r["outbound"] not in valid_tags:
            r["outbound"] = selector_tag
    if route.get("final") not in valid_tags:
        route["final"] = selector_tag

    with open("profile.json", "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, separators=(",", ":"))
    print(f"profile.json: {len(node_outbounds)} nodes, {len(country_groups)} country groups")


# ------------------------------------------------------------------ clash.yaml
def build_clash() -> None:
    data = yaml.safe_load(get(CLASH_URL).decode("utf-8"))
    proxies = data.get("proxies", [])

    by_country: dict[str, list] = collections.defaultdict(list)
    for p in proxies:
        if isinstance(p, dict) and p.get("name"):
            by_country[country_of(p["name"])].append(p["name"])

    country_groups: list[tuple[str, list[str]]] = []
    for cc, names in sorted(by_country.items(), key=lambda x: -len(x[1])):
        if cc == "OTHER":
            continue
        capped = names[:CAP_PER_COUNTRY]
        if len(capped) < MIN_NODES_FOR_GROUP and cc != "GLOBAL":
            continue
        country_groups.append((country_label(cc), capped))

    auto_names: list[str] = []
    iters = {label: iter(names) for label, names in country_groups}
    while len(auto_names) < AUTO_GROUP_SIZE:
        progressed = False
        for label in list(iters):
            n = next(iters[label], None)
            if n is not None:
                auto_names.append(n)
                progressed = True
                if len(auto_names) >= AUTO_GROUP_SIZE:
                    break
        if not progressed:
            break

    selector_name, auto_name = "🚀 VPN", "⚡ Автовыбор"
    groups = [
        {"name": selector_name, "type": "select",
         "proxies": [auto_name] + [label for label, _ in country_groups]},
        {"name": auto_name, "type": "url-test",
         "url": "http://www.gstatic.com/generate_204", "interval": 180,
         "tolerance": 50, "proxies": auto_names},
    ]
    for label, names in country_groups:
        groups.append({"name": label, "type": "url-test",
                       "url": "http://www.gstatic.com/generate_204",
                       "interval": 180, "tolerance": 50, "proxies": names})

    kept = {n for _, names in country_groups for n in names} | set(auto_names)
    kept_proxies = [p for p in proxies if isinstance(p, dict) and p.get("name") in kept]

    out = {"proxies": kept_proxies, "proxy-groups": groups,
           "rules": ["GEOIP,LAN,DIRECT,no-resolve", f"MATCH,{selector_name}"]}
    with open("clash.yaml", "w", encoding="utf-8") as f:
        yaml.dump(out, f, allow_unicode=True, default_flow_style=False, width=10**6)
    print(f"clash.yaml: {len(kept_proxies)} proxies, {len(country_groups)} country groups")


# -------------------------------------------------------------------- test.txt
def build_test_sub() -> None:
    """~6 share-ссылок (по одной на страну) в base64 — для быстрой проверки."""
    text = get(CONFIGS_URL).decode("utf-8", errors="replace")
    picked: dict[str, str] = {}
    for line in text.splitlines():
        line = line.strip()
        if not re.match(r"^(vless|vmess|trojan|ss|hysteria2)://", line):
            continue
        frag = line.rsplit("#", 1)[-1] if "#" in line else ""
        cc = country_of(frag)
        if cc in TEST_SUB_COUNTRIES and cc not in picked:
            # предпочитаем vless (reality) — но берём первую попавшуюся
            picked[cc] = line
        if len(picked) == len(TEST_SUB_COUNTRIES):
            break

    title = "🚀 Тест · пара серверов"
    header = f"#profile-title: base64:{base64.b64encode(title.encode()).decode()}\n"
    body = "\n".join(picked[cc] for cc in TEST_SUB_COUNTRIES if cc in picked) + "\n"
    payload = (header + body).encode("utf-8")
    with open("test.txt", "w", encoding="utf-8") as f:
        f.write(base64.b64encode(payload).decode("ascii"))
    print(f"test.txt: {len(picked)} servers ({', '.join(sorted(picked))})")


if __name__ == "__main__":
    build_singbox()
    build_clash()
    build_test_sub()
    sys.exit(0)