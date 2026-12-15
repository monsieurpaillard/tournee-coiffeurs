"""Réglages lus dans les variables d'environnement."""
import os


def env(nom: str, defaut: str = "") -> str:
    return os.environ.get(nom, defaut)


def database_url() -> str:
    url = env("DATABASE_URL", "sqlite:///./local.db")
    if url.startswith("postgres://"):
        url = "postgresql+psycopg://" + url[len("postgres://"):]
    elif url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    return url
