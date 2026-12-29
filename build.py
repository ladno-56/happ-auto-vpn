# -*- coding: utf-8 -*-
"""
Собирает файлы для Happ Desktop / Hiddify из публичных нод 0xRadikal/Free-v2ray-Configs:

  profile.json — JSON-МАССИВ Xray-конфигов (формат как у рабочих подписок типа cacaolink):
                 каждый элемент = отдельная группа в Happ с автовыбором сервера
                 (burstObservatory + balancer leastPing). Первый элемент — «⚡ Автовыбор»
                 по всему миру, дальше — пострановые группы («🇩🇪 Германия авто», ...).
  clash.yaml   — Clash/Mihomo конфиг с proxy-groups (для других клиентов)
  test.txt     — base64-подписка из ~6 share-ссылок для быстрой проверки

Ноды берутся из all/singbox.json и конвертируются sing-box -> xray outbound
(vless / vmess / trojan / shadowsocks; hysteria2 отбрасывается — Xray его не знает).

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

XRAY_NODE_TYPES = {"vless", "vmess", "trojan", "shadowsocks"}  # hysteria2 нет в Xray
NODE_TYPES = XRAY_NODE_TYPES | {"hysteria2", "tuic", "anytls"}

CAP_PER_COUNTRY = 25          # максимум нод в одной страновой группе
MIN_NODES_FOR_GROUP = 6       # ниже — страна не получает группу
AUTO_GROUP_SIZE = 100         # размер «⚡ Автовыбор»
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

# шифры, которые знает Xray (cfb/rc4/xchacha выкинуты — ядро Happ их не парсит)
SS_METHODS = {
    "aes-128-gcm", "aes-256-gcm", "chacha20-poly1305",
    "chacha20-ietf-poly1305",
    "2022-blake3-aes-128-gcm", "2022-blake3-aes-256-gcm",
    "2022-blake3-chacha20-poly1305",
}

RU_DOMAINS = [
    "geosite:private", "geosite:category-gov-ru", "geosite:category-ru",
    "domain:ru", "domain:su", "domain:sslip.io", "domain:nip.io",
    "domain:lan", "domain:ru.com", "domain:ru.net", "domain:moscow",
    "domain:tatar", "regexp:.*\\.xn--.*$",
]
RU_IPS = [
    "geoip:ru", "geoip:private", "10.0.0.0/8", "100.64.0.0/10",
    "172.16.0.0/12", "192.168.0.0/16", "169.254.0.0/16",
    "224.0.0.0/4", "255.255.255.255",
]


def flag(code: str) -> str:
    return "".join(chr(0x1F1E6 + ord(c) - 65) for c in code)


def country_label(cc: str) -> str:
    if cc == "GLOBAL":
        return "🌐 Глобальные"
    return f"{flag(cc)} {COUNTRY_NAMES_RU.get(cc, cc)}"


def get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "happ-vpn-builder/2.0"})
    with urllib.request.urlopen(req, timeout=180) as resp:
        return resp.read()


def country_of(tag: str) -> str:
    m = TAG_RE.match(tag or "")
    if m:
        return m.group(1)
    if (tag or "").startswith("Global"):
        return "GLOBAL"
    return "OTHER"


# ------------------------------------------------------- sing-box -> xray outbound
NET_MAP = {"ws": "ws", "tcp": "tcp", "grpc": "grpc", "http": "xhttp",
           "httpupgrade": "httpupgrade"}


def _host_str(host) -> str | None:
    """В sing-box host может быть массивом — xray ждёт строку."""
    if isinstance(host, list):
        return host[0] if host else None
    return host or None


def _fingerprint(o: dict) -> str:
    fp = ((o.get("tls") or {}).get("utls") or {}).get("fingerprint")
    return fp if fp in ("chrome", "firefox", "safari", "ios", "android",
                        "edge", "qq", "random", "360") else "chrome"


def _stream_settings(o: dict) -> dict:
    t = o.get("transport") or {}
    net = NET_MAP.get(t.get("type", "tcp"), "tcp")
    tls = o.get("tls") or {}
    reality = tls.get("reality") or {}
    if tls.get("enabled") and reality.get("public_key"):
        security = "reality"
    elif tls.get("enabled"):
        security = "tls"
    else:
        security = "none"

    ss: dict = {"network": net, "security": security}
    host = _host_str((t.get("headers") or {}).get("Host")) or _host_str(t.get("host"))
    path = t.get("path") or "/"

    if net == "ws":
        ws = {"path": path}
        if host:
            ws["host"] = host
        ss["wsSettings"] = ws
    elif net == "grpc":
        ss["grpcSettings"] = {"serviceName": t.get("service_name") or "",
                              "multiMode": False}
    elif net == "xhttp":
        x = {"path": path, "mode": "auto"}
        if host:
            x["host"] = host
        ss["xhttpSettings"] = x
    elif net == "httpupgrade":
        h = {"path": path}
        if host:
            h["host"] = host
        ss["httpupgradeSettings"] = h

    fp = _fingerprint(o)
    if security == "tls":
        tls_set = {"allowInsecure": False, "fingerprint": fp}
        sni = tls.get("server_name") or o.get("server")
        if sni:
            tls_set["serverName"] = sni
        ss["tlsSettings"] = tls_set
    elif security == "reality":
        sni = reality.get("server_name") or tls.get("server_name") or o.get("server")
        rs = {"publicKey": reality["public_key"],
              "shortId": reality.get("short_id") or "",
              "fingerprint": fp}
        if sni:
            rs["serverName"] = sni
        ss["realitySettings"] = rs
    return ss


def to_xray_outbound(o: dict) -> dict | None:
    """sing-box outbound -> xray outbound. None, если ноду не распознали."""
    proto = o.get("type")
    server, port = o.get("server"), o.get("server_port")
    tag = o.get("tag") or "node"
    if not server or not port or not tag:
        return None

    ss = _stream_settings(o)

    # Xray 26.10+ (PR #6303): vless/trojan без TLS/шифрования запрещены
    # на публичных адресах — такие ноды отбрасываем
    if proto in ("vless", "trojan") and ss["security"] == "none":
        return None

    if proto == "vless":
        user = {"id": o.get("uuid"), "encryption": "none", "level": 0}
        if o.get("flow"):
            user["flow"] = o["flow"]
        return {"tag": tag, "protocol": "vless",
                "settings": {"vnext": [{"address": server, "port": port,
                                        "users": [user]}]},
                "streamSettings": ss}

    if proto == "vmess":
        # Xray 26.x выкинул none/zero/plain для VMess — всё остальное в auto
        sec = o.get("security") or "auto"
        if sec not in ("auto", "aes-128-gcm", "chacha20-poly1305"):
            sec = "auto"
        return {"tag": tag, "protocol": "vmess",
                "settings": {"vnext": [{"address": server, "port": port,
                                        "users": [{"id": o.get("uuid"),
                                                   "security": sec,
                                                   "alterId": int(o.get("alter_id") or 0),
                                                   "level": 0}]}]},
                "streamSettings": ss}

    if proto == "trojan":
        return {"tag": tag, "protocol": "trojan",
                "settings": {"servers": [{"address": server, "port": port,
                                          "password": o.get("password")}]},
                "streamSettings": ss}

    if proto == "shadowsocks":
        method = o.get("method") or "aes-256-gcm"
        if method not in SS_METHODS:
            return None
        # плоский settings — работает и в Xray 26.10 (ядро Happ), и в свежих 26.12+
        return {"tag": tag, "protocol": "shadowsocks",
                "settings": {"address": server, "port": port,
                             "method": method,
                             "password": o.get("password")}}
    return None


# ------------------------------------------------------------------ profile.json
def _inbounds() -> list:
    sniff = {"enabled": True, "routeOnly": False,
             "destOverride": ["http", "tls", "quic"]}
    return [
        {"tag": "socks", "port": 10808, "listen": "127.0.0.1",
         "protocol": "socks", "settings": {"udp": True, "auth": "noauth"},
         "sniffing": sniff},
        {"tag": "http", "port": 10809, "listen": "127.0.0.1",
         "protocol": "http", "settings": {"allowTransparent": False},
         "sniffing": sniff},
    ]


def _group_config(remarks: str, nodes: list[dict]) -> dict:
    tags = [n["tag"] for n in nodes]
    return {
        "dns": {"servers": ["8.8.8.8", "1.1.1.1", "9.9.9.9"],
                "queryStrategy": "UseIP"},
        "routing": {
            "rules": [
                {"domain": RU_DOMAINS, "outboundTag": "direct"},
                {"ip": RU_IPS, "outboundTag": "direct"},
                {"protocol": ["bittorrent"], "outboundTag": "direct"},
                {"network": "tcp,udp", "balancerTag": "auto_balancer"},
            ],
            "balancers": [{
                "tag": "auto_balancer",
                "selector": tags,
                "strategy": {"type": "leastPing"},
                "fallbackTag": "direct",
            }],
            "domainMatcher": "hybrid",
            "domainStrategy": "IPOnDemand",
        },
        "inbounds": _inbounds(),
        "outbounds": nodes + [
            {"tag": "direct", "protocol": "freedom"},
            {"tag": "block", "protocol": "blackhole"},
        ],
        "burstObservatory": {
            "pingConfig": {
                "timeout": "3s", "interval": "3m", "sampling": 3,
                "httpMethod": "GET",
                "destination": "https://www.gstatic.com/generate_204",
                "connectivity": "https://ya.ru/favicon.ico",
            },
            "subjectSelector": tags,
        },
        "remarks": remarks,
    }


def build_xray_array() -> None:
    cfg = json.loads(get(SINGBOX_URL).decode("utf-8"))

    nodes_by_country: dict[str, list] = collections.defaultdict(list)
    seen_tags: set[str] = set()
    converted = 0
    for ob in cfg["outbounds"]:
        if ob.get("type") not in XRAY_NODE_TYPES:
            continue
        xob = to_xray_outbound(ob)
        if xob is None or xob["tag"] in seen_tags:
            continue
        cc = country_of(xob["tag"])
        if cc == "OTHER":
            continue
        seen_tags.add(xob["tag"])
        nodes_by_country[cc].append(xob)
        converted += 1

    # страновые группы (отсортированы по размеру, с капом)
    country_groups: list[tuple[str, list]] = []
    for cc, nodes in sorted(nodes_by_country.items(), key=lambda x: -len(x[1])):
        if len(nodes) < MIN_NODES_FOR_GROUP:
            continue
        label = f"{country_label(cc)} авто"
        country_groups.append((label, nodes[:CAP_PER_COUNTRY]))

    # «⚡ Автовыбор» — round-robin по всем странам
    auto_nodes: list[dict] = []
    iters = {label: iter(nodes) for label, nodes in country_groups}
    while len(auto_nodes) < AUTO_GROUP_SIZE:
        progressed = False
        for label in list(iters):
            n = next(iters[label], None)
            if n is not None:
                auto_nodes.append(n)
                progressed = True
                if len(auto_nodes) >= AUTO_GROUP_SIZE:
                    break
        if not progressed:
            break

    elements = [_group_config("⚡ Автовыбор (весь мир)", auto_nodes)]
    for label, nodes in country_groups:
        elements.append(_group_config(label, nodes))

    with open("profile.json", "w", encoding="utf-8") as f:
        json.dump(elements, f, ensure_ascii=False, separators=(",", ":"))
    print(f"profile.json: {len(elements)} groups ({len(country_groups)} countries + auto), "
          f"{converted} nodes converted, auto={len(auto_nodes)}")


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
        capped = names[:CAP_PER_COUNTRY * 2]
        if len(capped) < MIN_NODES_FOR_GROUP and cc != "GLOBAL":
            continue
        country_groups.append((f"{country_label(cc)} авто", capped))

    auto_names: list[str] = []
    iters = {label: iter(names) for label, names in country_groups}
    while len(auto_names) < AUTO_GROUP_SIZE * 2:
        progressed = False
        for label in list(iters):
            n = next(iters[label], None)
            if n is not None:
                auto_names.append(n)
                progressed = True
                if len(auto_names) >= AUTO_GROUP_SIZE * 2:
                    break
        if not progressed:
            break

    selector_name, auto_name = "🚀 VPN", "⚡ Автовыбор"
    groups = [
        {"name": selector_name, "type": "select",
         "proxies": [auto_name] + [label for label, _ in country_groups],
         "default": auto_name},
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
    build_xray_array()
    build_clash()
    build_test_sub()
    sys.exit(0)