# Tournée coiffeurs — Maison Amarante

Appli web mobile qui prépare la tournée vélo mensuelle des coiffeurs : elle propose un bouquet par arrêt
(jamais un bouquet que le client a eu dans les 12 derniers mois, réutilisation des bouquets repris en route,
5 bouquets au plus sur le vélo), se valide par swipe, génère la feuille de route et tient l'historique.

- Conception : `docs/superpowers/specs/2026-12-15-tournee-coiffeurs-design.md`
- Plan : `docs/superpowers/plans/2026-12-15-tournee-coiffeurs.md`

## Lancer en local

```bash
pip install -r requirements.txt
export APP_PASSWORD=essai SECRET_KEY=$(python -c "import secrets;print(secrets.token_urlsafe(48))")
python -m coiffeurs.seed.seed --photos coiffeurs/seed/photos      # base SQLite locale (local.db) + photos
uvicorn coiffeurs.main:create_app --factory --reload
```

## Tests

```bash
pytest
```

## Variables d'environnement

| Variable | Rôle |
|---|---|
| `DATABASE_URL` | Base Postgres (SQLite `local.db` par défaut) |
| `APP_PASSWORD` | Mot de passe unique de l'appli |
| `ACCES_LIBRE` | `1` pour ouvrir l'appli sans mot de passe (toute personne ayant l'adresse peut alors tout modifier) |
| `SECRET_KEY` | Clé de signature des sessions |
| `PHOTO_BACKEND` | `local` (défaut) ou `supabase` |
| `CONTACTS` | Numéros affichés en fin de feuille : `Nom 06 00 00 00 00;Nom 06 …` |
| `SUPABASE_URL`, `SUPABASE_SERVICE_KEY` | Stockage des photos (bucket public `bouquets`) |

## Organisation du code

- `coiffeurs/planner.py` : calcul pur des propositions et des chargements du vélo.
- `coiffeurs/services.py` : vie d'une tournée (créer, refuser, choisir, clôturer) et état des lieux.
- `coiffeurs/feuille.py`, `coiffeurs/pdf.py` : feuille de route (page publique `/f/{jeton}` et PDF).
- `coiffeurs/routes/` : écrans. `coiffeurs/seed/` : données de départ tirées du Catalogue Coiffeur.
