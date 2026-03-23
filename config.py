"""Конфигурация скрипта."""

BASE_URL = "https://mangabuff.ru"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)
REQUEST_TIMEOUT = 30

REQUEST_DELAY = 1.3

# Файл со списком пользователей
USERS_FILE = "users.txt"

# Останавливать сканирование каталога при обнаружении знакомых карточек
STOP_CATALOG_ON_KNOWN = True