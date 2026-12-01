"""Détection des URL de démonstration / jetables.

Les jeux de données de démo utilisaient des domaines réservés (RFC 2606) comme
``example.es``. Ces liens ne doivent jamais être présentés comme des preuves
sourcées : on les filtre à l'affichage et on refuse de les enregistrer.
"""

from __future__ import annotations

from urllib.parse import urlparse

PLACEHOLDER_HOSTS = {
    "example.com",
    "example.es",
    "example.org",
    "example.net",
    "example.edu",
    "localhost",
    "127.0.0.1",
    "0.0.0.0",
    "test.com",
    "test.local",
}

PLACEHOLDER_SUFFIXES = (
    ".example.com",
    ".example.es",
    ".example.org",
    ".example.net",
    ".invalid",
    ".test",
    ".local",
)


def _hostname(url: str) -> str:
    value = url.strip().lower()
    if not value or value.startswith(("javascript:", "data:")):
        return ""
    if value.startswith(("http://", "https://")):
        return (urlparse(value).hostname or "").strip()
    return value.split("/", 1)[0].split(":", 1)[0].strip()


def is_placeholder_url(url: str | None) -> bool:
    """Vrai si l'URL pointe vers un domaine de démonstration / non routable."""
    if not url:
        return False
    host = _hostname(url)
    if not host:
        return False
    if host in PLACEHOLDER_HOSTS:
        return True
    return host.endswith(PLACEHOLDER_SUFFIXES)
