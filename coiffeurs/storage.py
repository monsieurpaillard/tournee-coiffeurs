"""Enregistrement des photos : disque local (dev, tests) ou Supabase Storage (production)."""
from pathlib import Path

import httpx

from coiffeurs import config

DOSSIER_LOCAL = Path(config.env("PHOTO_DIR") or Path(__file__).parent / "static" / "photos")
BUCKET = "bouquets"


def enregistrer(nom: str, contenu: bytes, type_mime: str = "image/jpeg") -> str:
    """Enregistre la photo et renvoie l'adresse à mettre dans Bouquet.photo."""
    if config.env("PHOTO_BACKEND", "local") == "supabase":
        base = config.env("SUPABASE_URL").rstrip("/")
        cle = config.env("SUPABASE_SERVICE_KEY")
        r = httpx.post(
            f"{base}/storage/v1/object/{BUCKET}/{nom}",
            content=contenu,
            headers={"Authorization": f"Bearer {cle}", "apikey": cle, "Content-Type": type_mime, "x-upsert": "true"},
            timeout=60,
        )
        r.raise_for_status()
        return f"{base}/storage/v1/object/public/{BUCKET}/{nom}"
    DOSSIER_LOCAL.mkdir(parents=True, exist_ok=True)
    (DOSSIER_LOCAL / nom).write_bytes(contenu)
    return f"/photos/{nom}"
