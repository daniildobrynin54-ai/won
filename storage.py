"""Хранилище данных карточек и предложений пользователей — SQLite."""

import sqlite3
import csv
import json
from datetime import datetime
from typing import List
from contextlib import contextmanager

DB_FILE = "mangabuff.db"
REPORT_FILE = "report.json"
CSV_FILE = "report.csv"


@contextmanager
def get_db():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")    # быстрые параллельные записи
    conn.execute("PRAGMA synchronous=NORMAL")  # баланс скорость/надёжность
    conn.execute("PRAGMA cache_size=-64000")   # 64 MB кэш
    conn.execute("PRAGMA temp_store=MEMORY")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    """Создаёт таблицы если их нет."""
    with get_db() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS cards (
                card_id    TEXT PRIMARY KEY,
                name       TEXT,
                rank       TEXT,
                manga_name TEXT,
                added_at   TEXT
            );
            CREATE TABLE IF NOT EXISTS user_offers (
                user_id    TEXT,
                card_id    TEXT,
                user_url   TEXT,
                scraped_at TEXT,
                PRIMARY KEY (user_id, card_id)
            );
            CREATE INDEX IF NOT EXISTS idx_offers_card ON user_offers(card_id);
            CREATE INDEX IF NOT EXISTS idx_cards_rank  ON cards(rank);
        """)


def update_cards_db(new_cards: List[dict]) -> int:
    """Сохраняет пачку карточек. Возвращает число новых."""
    if not new_cards:
        return 0
    now = datetime.now().isoformat()
    rows = [(str(c["card_id"]), c["name"], c["rank"], c["manga_name"], now)
            for c in new_cards]
    with get_db() as conn:
        before = conn.execute("SELECT COUNT(*) FROM cards").fetchone()[0]
        conn.executemany(
            "INSERT OR IGNORE INTO cards(card_id,name,rank,manga_name,added_at) "
            "VALUES(?,?,?,?,?)", rows)
        conn.executemany(
            "UPDATE cards SET name=?,rank=?,manga_name=? WHERE card_id=?",
            [(c["name"], c["rank"], c["manga_name"], str(c["card_id"])) for c in new_cards])
        after = conn.execute("SELECT COUNT(*) FROM cards").fetchone()[0]
    return after - before


def get_known_card_ids(card_ids: List[str]) -> set:
    """Возвращает уже известные card_id из переданного списка."""
    if not card_ids:
        return set()
    with get_db() as conn:
        ph = ",".join("?" * len(card_ids))
        rows = conn.execute(
            f"SELECT card_id FROM cards WHERE card_id IN ({ph})", card_ids
        ).fetchall()
    return {r["card_id"] for r in rows}


def update_user_offers(user_id: str, user_url: str, card_ids: List[str]) -> None:
    """Заменяет список карточек пользователя."""
    now = datetime.now().isoformat()
    with get_db() as conn:
        conn.execute("DELETE FROM user_offers WHERE user_id=?", (user_id,))
        if card_ids:
            conn.executemany(
                "INSERT OR REPLACE INTO user_offers(user_id,card_id,user_url,scraped_at) "
                "VALUES(?,?,?,?)",
                [(user_id, cid, user_url, now) for cid in card_ids])


def build_report() -> List[dict]:
    """Агрегирует отчёт из БД одним SQL-запросом."""
    with get_db() as conn:
        rows = conn.execute("""
            SELECT uo.card_id,
                   c.name, c.rank, c.manga_name,
                   COUNT(DISTINCT uo.user_id) AS cnt,
                   MIN(uo.scraped_at)          AS first_found
            FROM user_offers uo
            LEFT JOIN cards c ON c.card_id = uo.card_id
            GROUP BY uo.card_id
            ORDER BY cnt DESC
        """).fetchall()
    return [{
        "card_id":    r["card_id"],
        "name":       r["name"] or "Неизвестно",
        "rank":       r["rank"] or "?",
        "manga_name": r["manga_name"] or "Неизвестно",
        "count":      r["cnt"],
        "first_found": r["first_found"],
        "link":       f"https://mangabuff.ru/cards/{r['card_id']}/users",
    } for r in rows]


def save_report(report: List[dict]) -> None:
    """Сохраняет отчёт в JSON и CSV."""
    with open(REPORT_FILE, "w", encoding="utf-8") as f:
        json.dump({"generated_at": datetime.now().isoformat(), "cards": report},
                  f, ensure_ascii=False, indent=2)
    with open(CSV_FILE, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Имя карточки","Ранг","Манга",
                    "Количество пользователей","Дата первой находки","Ссылка"])
        for r in report:
            w.writerow([r["name"], r["rank"], r["manga_name"], r["count"],
                        r["first_found"][:10] if r["first_found"] else "",
                        r["link"]])
    print(f"  ✅ Отчёт сохранён: {REPORT_FILE} и {CSV_FILE}")


def db_stats() -> dict:
    with get_db() as conn:
        return {
            "cards":  conn.execute("SELECT COUNT(*) FROM cards").fetchone()[0],
            "users":  conn.execute("SELECT COUNT(DISTINCT user_id) FROM user_offers").fetchone()[0],
            "offers": conn.execute("SELECT COUNT(*) FROM user_offers").fetchone()[0],
        }