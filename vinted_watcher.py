import json
import os
from urllib.parse import parse_qs, urlparse
import requests

BOT_TOKEN = os.environ["TG_BOT_TOKEN"]
CHAT_ID = os.environ["TG_CHAT_ID"]
SEARCH_URL = "https://www.vinted.pl/catalog?search_text=warhammer&order=newest_first"
STATE_FILE = "seen_items.json"

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


def load_seen_ids() -> set[int]:
    if not os.path.exists(STATE_FILE):
        return set()
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return {int(x) for x in json.load(f)}
    except Exception:
        return set()


def save_seen_ids(seen: set[int]) -> None:
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(sorted(seen)[-2000:], f)


def build_api_params(search_url: str) -> dict:
    qs = parse_qs(urlparse(search_url).query)
    params = {"page": "1", "per_page": "20", "order": "newest_first"}
    for key, values in qs.items():
        clean = key.replace("[]", "")
        if clean not in {"page", "per_page", "order"} and values:
            params[clean] = values[0]
    return params


def send_telegram(session: requests.Session, item: dict) -> None:
    item_id = item.get("id")
    title = item.get("title") or "Без названия"
    price = item.get("price") or "?"
    currency = item.get("currency") or "PLN"
    url = item.get("url") or f"https://www.vinted.pl/items/{item_id}"
    caption = f"{title}\nЦена: {price} {currency}\n{url}"

    photo_obj = item.get("photo") or {}
    photo_url = photo_obj.get("full_size_url") or photo_obj.get("url")
    tg_base = f"https://api.telegram.org/bot{BOT_TOKEN}"

    if photo_url:
        r = session.post(
            f"{tg_base}/sendPhoto",
            data={"chat_id": CHAT_ID, "photo": photo_url, "caption": caption[:1024]},
            timeout=20,
        )
        if r.ok:
            return

    session.post(
        f"{tg_base}/sendMessage",
        data={"chat_id": CHAT_ID, "text": caption[:4096]},
        timeout=20,
    )


def main() -> None:
    session = requests.Session()
    session.get(
        "https://www.vinted.pl",
        headers={"User-Agent": USER_AGENT, "Accept-Language": "pl-PL,pl;q=0.9,en;q=0.8"},
        timeout=20,
    )
    resp = session.get(
        "https://www.vinted.pl/api/v2/catalog/items",
        params=build_api_params(SEARCH_URL),
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/json, text/plain, */*",
            "Referer": SEARCH_URL,
        },
        timeout=20,
    )
    print(f"HTTP status: {resp.status_code}")
    resp.raise_for_status()

    items = resp.json().get("items") or []
    seen = load_seen_ids()
    first_run = len(seen) == 0
    new_items = []

    for item in items:
        iid = item.get("id")
        if iid is not None and int(iid) not in seen:
            seen.add(int(iid))
            new_items.append(item)

    if first_run:
        print(f"Первый запуск: запомнено {len(seen)} лотов.")
    else:
        print(f"Новых лотов: {len(new_items)}")
        for item in reversed(new_items):
            send_telegram(session, item)

    save_seen_ids(seen)


if __name__ == "__main__":
    main()
cd ~
curl -L -o vinted_watcher.py https://raw.githubusercontent.com/Homik9345/Vinted/main/vinted_watcher.py

