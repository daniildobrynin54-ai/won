"""Скрапер каталога карточек с mangabuff.ru/cards."""

import time
from typing import List, Tuple
from bs4 import BeautifulSoup

from config import BASE_URL, REQUEST_TIMEOUT
from storage import init_db, update_cards_db, get_known_card_ids


def parse_cards_from_html(html: str) -> Tuple[List[dict], int]:
    soup = BeautifulSoup(html, "html.parser")
    cards = []
    for wrapper in soup.select(".manga-cards__item-wrapper"):
        rank = wrapper.get("data-rank", "").strip()
        item = wrapper.select_one(".manga-cards__item")
        if not item:
            continue
        card_id = item.get("data-card-id", "").strip()
        if card_id:
            cards.append({
                "card_id":    card_id,
                "name":       item.get("data-name", "").strip(),
                "rank":       rank,
                "manga_name": item.get("data-manga-name", "").strip(),
            })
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
    return cards, last_page


def scrape_all_cards(session, start_page: int = 1,
                     stop_on_known: bool = True, delay: float = 0.5) -> int:
    """Скрапит каталог и сохраняет карточки в SQLite."""
    init_db()
    print(f"\n📚 Обновление каталога карточек...")

    total_added = 0
    page = start_page
    last_page = None

    while True:
        url = f"{BASE_URL}/cards?page={page}"
        print(f"  📄 Страница {page}/{last_page or '?'}...", end=" ", flush=True)
        try:
            response = session.get(url, timeout=REQUEST_TIMEOUT)
            if response.status_code != 200:
                print(f"❌ HTTP {response.status_code}")
                break
        except Exception as e:
            print(f"❌ {e}")
            break

        cards, detected_last = parse_cards_from_html(response.text)
        if last_page is None:
            last_page = detected_last
            print(f"(всего: {last_page} стр.)", end=" ", flush=True)

        if not cards:
            print("⚠️ Нет карточек")
            break

        # Умная остановка: проверяем известные через БД (без загрузки всего в память)
        if stop_on_known and page > start_page:
            ids = [str(c["card_id"]) for c in cards]
            known = get_known_card_ids(ids)
            if len(known) == len(ids):
                print(f"ℹ️ Все {len(ids)} карточек уже в БД — стоп")
                break

        added = update_cards_db(cards)
        total_added += added
        print(f"✅ +{added} новых ({len(cards)} на странице)")

        if last_page and page >= last_page:
            print(f"  ✅ Последняя страница")
            break

        page += 1
        time.sleep(delay)

    print(f"\n  📊 Добавлено новых карточек: {total_added}")
    return total_added