"""Менеджер прокси (заглушка — расширяйте по необходимости)."""

from typing import Optional, Dict


class ProxyManager:
    """Простой менеджер прокси."""

    def __init__(self, proxy_url: Optional[str] = None):
        """
        Args:
            proxy_url: URL прокси, например 'http://user:pass@host:port'
                       или None для отключения прокси
        """
        self._proxy_url = proxy_url

    def is_enabled(self) -> bool:
        return self._proxy_url is not None

    def get_proxies(self) -> Dict[str, str]:
        if not self._proxy_url:
            return {}
        return {
            "http": self._proxy_url,
            "https": self._proxy_url,
        }