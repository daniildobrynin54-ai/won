"""Скрапер предложений пользователей."""

import re
import time
from typing import List, Optional
from bs4 import BeautifulSoup

from config import BASE_URL, REQUEST_TIMEOUT
from storage import init_db, update_user_offers

# При 429 ждём столько секунд перед повтором
RETRY_WAIT = 60
MAX_RETRIES = 5


def extract_user_id(user_url: str) -> Optional[str]:
    match = re.search(r"/users/(\d+)", user_url)
    return match.group(1) if match else None


def get_with_retry(session, url: str) -> Optional[object]:
    """GET запрос с автоматическим retry при 429."""
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            r = session.get(url, timeout=REQUEST_TIMEOUT)
            if r.status_code == 200:
                return r
            elif r.status_code == 429:
                wait = RETRY_WAIT * attempt
                print(f"\n    ⏳ 429 Rate limit — жду {wait} сек (попытка {attempt}/{MAX_RETRIES})...",
                      end=" ", flush=True)
                time.sleep(wait)
            else:
                print(f"\n    ❌ HTTP {r.status_code}")
                return None
        except Exception as e:
            print(f"\n    ❌ Ошибка: {e}")
            if attempt < MAX_RETRIES:
                time.sleep(RETRY_WAIT)
            else:
                return None
    print(f"\n    ❌ Все {MAX_RETRIES} попыток исчерпаны")
    return None


def parse_offers_page(html: str):
    soup = BeautifulSoup(html, "html.parser")
    card_ids = [
        item.get("data-card-id", "").strip()
        for item in soup.select(".manga-cards__item")
        if item.get("data-card-id", "").strip()
    ]
    last_page = 1
    for a in soup.select(".pagination .pagination__button a"):
        href = a.get("href", "")
        if "page=" in href:
            try:
                num = int(href.split("page=")[-1])
                if num > last_page:
                    last_page = num
            except ValueError:
                pass
    return card_ids, last_page


def scrape_user_offers(session, user_id: str, delay: float = 1.5) -> List[str]:
    """Собирает карточки из вкладки 'Хочу' (дефолтная, без type_w)."""
    all_ids = []
    page = 1
    last_page = None

    while True:
        url = f"{BASE_URL}/cards/{user_id}/offers?page={page}"
        r = get_with_retry(session, url)
        if r is None:
            break

        ids, detected_last = parse_offers_page(r.text)
        if last_page is None:
            last_page = detected_last

        if not ids:
            break

        all_ids.extend(ids)

        if last_page and page >= last_page:
            break

        page += 1
        time.sleep(delay)

    return all_ids


def load_users_list(filepath: str) -> List[str]:
    users = []
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#"):
                    users.append(line)
    except FileNotFoundError:
        print(f"❌ Файл {filepath} не найден")
    return users


def scrape_all_users(session, users_file: str = "users.txt", delay: float = 1.5) -> None:
    """Каждый запуск полностью пересобирает данные всех пользователей."""
    init_db()
    users = load_users_list(users_file)
    if not users:
        print(f"⚠️ Список пользователей пуст или файл '{users_file}' не найден")
        return

    print(f"\n👥 Обработка {len(users)} пользователей...")

    for i, user_url in enumerate(users, 1):
        user_id = extract_user_id(user_url)
        if not user_id:
            print(f"  [{i}/{len(users)}] ⚠️ Не удалось извлечь ID: {user_url}")
            continue

        print(f"  [{i}/{len(users)}] 👤 {user_id}...", end=" ", flush=True)
        card_ids = scrape_user_offers(session, user_id, delay=delay)
        update_user_offers(user_id, user_url, card_ids)
        print(f"✅ {len(card_ids)} карточек")
        time.sleep(delay)