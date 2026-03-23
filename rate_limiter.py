"""Обёртка для requests.Session с rate limiting."""

import time
import threading
import requests


class RateLimitedSession:
    """
    Обёртка над requests.Session с ограничением частоты запросов.
    """

    def __init__(self, session: requests.Session, min_interval: float = 0.3):
        self._session = session
        self._min_interval = min_interval
        self._last_request_time = 0.0
        self._lock = threading.Lock()

    def _wait(self):
        with self._lock:
            elapsed = time.time() - self._last_request_time
            if elapsed < self._min_interval:
                time.sleep(self._min_interval - elapsed)
            self._last_request_time = time.time()

    def get(self, url, **kwargs):
        self._wait()
        return self._session.get(url, **kwargs)

    def post(self, url, **kwargs):
        self._wait()
        return self._session.post(url, **kwargs)

    @property
    def headers(self):
        return self._session.headers

    @property
    def cookies(self):
        return self._session.cookies

    @property
    def proxies(self):
        return self._session.proxies

    def __getattr__(self, name):
        return getattr(self._session, name)