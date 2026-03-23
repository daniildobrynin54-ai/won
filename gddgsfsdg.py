# migrate.py — запустить один раз
import json, sqlite3
from storage import init_db, update_cards_db

init_db()
with open("cards_db.json") as f:
    db = json.load(f)

cards = [{"card_id": k, **v} for k, v in db.items()]
# батчами по 1000
for i in range(0, len(cards), 1000):
    update_cards_db(cards[i:i+1000])
    print(f"{i+1000}/{len(cards)}")