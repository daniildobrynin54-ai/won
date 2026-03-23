"""
Главный скрипт.

Использование:
    python main.py --email you@mail.com --password yourpass
    python main.py --email you@mail.com --password yourpass --skip-catalog
    python main.py --email you@mail.com --password yourpass --skip-users
    python main.py --report-only
    python main.py --stats
"""

import argparse
import sys

from auth import login
from proxy_manager import ProxyManager
from card_scraper import scrape_all_cards
from user_scraper import scrape_all_users
from storage import init_db, build_report, save_report, db_stats
from config import REQUEST_DELAY, USERS_FILE, STOP_CATALOG_ON_KNOWN


def parse_args():
    p = argparse.ArgumentParser(description="Скрапер карточек mangabuff.ru")
    p.add_argument("--email",    help="Email для входа")
    p.add_argument("--password", help="Пароль")
    p.add_argument("--users",    default=USERS_FILE, help="Файл пользователей")
    p.add_argument("--proxy",    default=None,       help="URL прокси")
    p.add_argument("--delay",    type=float, default=REQUEST_DELAY)
    p.add_argument("--skip-catalog", action="store_true")
    p.add_argument("--skip-users",   action="store_true")
    p.add_argument("--report-only",  action="store_true",
                   help="Только пересчитать отчёт")
    p.add_argument("--full-catalog", action="store_true",
                   help="Не останавливаться на знакомых карточках")
    p.add_argument("--catalog-start-page", type=int, default=1)
    p.add_argument("--stats", action="store_true",
                   help="Показать статистику БД и выйти")
    return p.parse_args()


def print_report_summary(report):
    print(f"\n📊 Топ карточек ({len(report)} всего):")
    print(f"{'Имя':<30} {'Ранг':<5} {'Польз.'}")
    print("-" * 50)
    for row in report[:25]:
        name = row["name"][:28] + ".." if len(row["name"]) > 30 else row["name"]
        print(f"{name:<30} {row['rank']:<5} {row['count']}")
    if len(report) > 25:
        print(f"  ... ещё {len(report)-25} в report.csv")


def main():
    args = parse_args()
    init_db()

    if args.stats:
        s = db_stats()
        print(f"\n📦 БД: {s['cards']} карточек | {s['users']} пользователей | {s['offers']} предложений")
        return 0

    if args.report_only:
        print("📋 Строим отчёт...")
        report = build_report()
        save_report(report)
        print_report_summary(report)
        return 0

    if not args.email or not args.password:
        print("❌ Нужны --email и --password")
        return 1

    print(f"\n🔐 Авторизация ({args.email})...")
    proxy_manager = ProxyManager(args.proxy) if args.proxy else None
    session = login(args.email, args.password, proxy_manager)
    if session is None:
        print("❌ Авторизация не удалась")
        return 1
    print("✅ Авторизован!")

    if not args.skip_catalog:
        scrape_all_cards(
            session,
            start_page=args.catalog_start_page,
            stop_on_known=not args.full_catalog and STOP_CATALOG_ON_KNOWN,
            delay=args.delay
        )
    else:
        print("⏭️  Каталог пропущен")

    if not args.skip_users:
        scrape_all_users(session, users_file=args.users, delay=args.delay)
    else:
        print("⏭️  Пользователи пропущены")

    print("\n📋 Строим отчёт...")
    report = build_report()
    save_report(report)
    print_report_summary(report)
    print("\n✅ Готово!")
    return 0


if __name__ == "__main__":
    sys.exit(main())