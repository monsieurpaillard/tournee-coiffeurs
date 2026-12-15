"""Crée les tables manquantes au démarrage (sans toucher aux données)."""
from coiffeurs import db, models  # noqa: F401

if __name__ == "__main__":
    db.Base.metadata.create_all(db.get_engine())
    print("Tables prêtes.")
