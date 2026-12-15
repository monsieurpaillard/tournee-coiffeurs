# Tournée coiffeurs — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Une appli web mobile qui propose les bouquets de la tournée vélo des coiffeurs, se valide par swipe, génère la feuille de route et tient l'historique.

**Architecture:** Appli FastAPI rendue côté serveur (Jinja2) avec un peu de JavaScript pour le swipe. Le calcul des propositions est un module pur (`app/planner.py`), sans base ni réseau ; une couche de services le relie à la base. La feuille de route est une page publique à jeton, doublée d'un PDF.

**Tech Stack:** Python 3.12, FastAPI, Jinja2, SQLAlchemy 2 (ORM), Postgres Supabase en production et SQLite en test, fpdf2 pour le PDF, pytest, Supabase Storage pour les photos, Railway pour l'hébergement.

**Spec:** `docs/superpowers/specs/2026-12-15-tournee-coiffeurs-design.md`

## Global Constraints

- Interface en français, pensée pour un téléphone (largeur 375 px), installable (manifest).
- Jamais de bouquet proposé à un lieu qui l'a eu dans les 12 derniers mois (365 jours avant la date de tournée).
- Capacité du vélo : 5 bouquets (`CAPACITE = 5`).
- Bouquet de saison `noel` proposable seulement si le mois de la tournée est 11 ou 12.
- Mot de passe unique (`APP_PASSWORD`) ; la feuille livreur est publique sous `/f/{token}` (jeton `secrets.token_urlsafe(16)`).
- Colonnes de listes (`couleurs`, `aime`, `evite`, `chargements`, `exclus`) en JSON, pour rester compatibles SQLite et Postgres.
- Vocabulaire fermé. Couleurs : `blanc rose rouge orange jaune violet vert bleu`. Formes : `rond_360 haut touffu graphique`. Saisons : `toutes noel automne printemps_ete`.
- Aucune création payante (projet Supabase, service Railway) sans prix annoncé et accord de Romain.
- Un commit par tâche au minimum ; tests écrits avant le code.

## Review Focus

1. **Stock insuffisant** : aucun bouquet permis pour un arrêt → l'arrêt affiche « aucun bouquet disponible », la tournée et la feuille restent utilisables. (Test en tâche 2.)
2. **Refus en série** sur un même arrêt jusqu'à épuisement des candidats → pas de boucle, même message que ci-dessus. (Tâche 4.)
3. **Bouquet sans numéro ni photo** (« automne non numéroté ») → la carte de swipe, la feuille et le PDF s'affichent avec son nom. (Tâche 6.)
4. **Clôture avec correction** : le bouquet réellement posé diffère du prévu → le bouquet prévu retourne à l'atelier, le posé est en place, et une tournée clôturée ne se reclôture pas. (Tâche 7.)
5. **Nouvelle tournée alors que la précédente n'est pas clôturée** → refus avec un message clair, car les positions seraient fausses. (Tâche 4.)

---

## File Structure

```
app/
  main.py          création de l'appli, sessions, montage des routes
  config.py        lecture des variables d'environnement
  db.py            moteur et session SQLAlchemy
  models.py        Lieu, Emplacement, Bouquet, Tournee, Arret, Mouvement, Exclusion
  auth.py          connexion par mot de passe, dépendance require_login
  planner.py       calcul pur des propositions et des chargements
  services.py      tournées : créer, replanifier, valider, refuser, choisir, clôturer
  feuille.py       modèle de vue de la feuille de route
  pdf.py           PDF de la feuille (fpdf2)
  storage.py       enregistrement des photos (Supabase ou disque local)
  routes/          etat.py, tournees.py, feuille.py, catalogue.py
  templates/       base, login, etat, tournee, swipe, feuille, cloture, catalogue
  static/          app.css, swipe.js, manifest.json
seed/
  normalise.py     (existe : data/normalise.py, à déplacer)
  lieux.json  bouquets_tags.json  etat_initial.json  historique.json
  seed.py          chargement idempotent de la base
tests/
```

---

### Task 1: Socle — projet, modèles, connexion

**Files:** Create `requirements.txt`, `app/{main,config,db,models,auth}.py`, `app/templates/{base,login}.html`, `app/static/{app.css,manifest.json}`, `tests/conftest.py`, `tests/test_auth.py`

**Interfaces — Produces:**
- `app.main.create_app() -> FastAPI`
- `app.db.get_session()` (dépendance FastAPI), `app.db.Base`
- `tests/conftest.py` : fixtures `session` (SQLite en mémoire, tables créées) et `client` (TestClient déjà connecté)
- Modèles et colonnes :
  - `Lieu(id, nom, type['salon'|'autre'], adresse, ville, client_final, gouts_texte, aime, evite, forme_aimee, frequence=1, ordre, demi_journee['matin'|'aprem'], actif=True)`
  - `Emplacement(id, lieu_id, libelle, consigne)`
  - `Bouquet(id, numero unique nullable, nom, photo, couleurs, forme, saison='toutes', statut['atelier'|'en_place'|'retire'], emplacement_id nullable, a_confirmer=False)`
  - `Tournee(id, numero, date, statut['brouillon'|'validee'|'cloturee'], token, chargements, exclus)`
  - `Arret(id, tournee_id, lieu_id, ordre, demi_journee)`
  - `Mouvement(id, arret_id, emplacement_id, bouquet_repris_id, bouquet_pose_id, origine['atelier'|'repris'], origine_arret_ordre, statut['propose'|'valide'|'realise'], exception, note)`
  - `Exclusion(id, lieu_id, bouquet_id)`

- [ ] **Step 1: Tests**

```python
def test_page_protegee_redirige_vers_login(anon_client):
    r = anon_client.get("/", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/login"

def test_mauvais_mot_de_passe_refuse(anon_client):
    assert anon_client.post("/login", data={"password": "faux"}).status_code == 401

def test_bon_mot_de_passe_ouvre_la_session(anon_client):
    r = anon_client.post("/login", data={"password": "test"}, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/"
```

- [ ] **Step 2:** `pytest tests/test_auth.py -v` → FAIL (module absent).
- [ ] **Step 3:** Écrire `config.py` (`DATABASE_URL`, `APP_PASSWORD`, `SECRET_KEY`, `PHOTO_BACKEND`, `SUPABASE_URL`, `SUPABASE_SERVICE_KEY`), `db.py`, `models.py`, `auth.py` (comparaison par `secrets.compare_digest`, session Starlette), `main.py`, les gabarits et le manifest.
- [ ] **Step 4:** `pytest tests/test_auth.py -v` → 3 PASS.
- [ ] **Step 5:** Commit « socle : modèles et connexion ».

---

### Task 2: Calcul des propositions (`app/planner.py`)

**Files:** Create `app/planner.py`, `tests/test_planner.py`

**Interfaces — Produces:**

```python
CAPACITE = 5
MOIS_SAISON = {"toutes": range(1, 13), "noel": (11, 12),
               "automne": (9, 10, 11), "printemps_ete": range(3, 9)}

@dataclass(frozen=True)
class BouquetInfo: id: int; couleurs: frozenset[str]; forme: str | None; saison: str
@dataclass(frozen=True)
class Slot:
    ordre: int; emplacement_id: int; lieu_id: int; demi_journee: str
    en_place: int | None            # bouquet à reprendre
    aime: frozenset[str]; evite: frozenset[str]; forme_aimee: str | None
    verrou: int | None = None       # bouquet déjà validé pour ce slot
@dataclass
class Contexte:
    date: date; slots: list[Slot]; bouquets: dict[int, BouquetInfo]
    atelier: set[int]                              # bouquets supposés au stock
    derniere_pose: dict[tuple[int, int], date]     # (lieu_id, bouquet_id) -> date
    dernier_mouvement: dict[int, date]             # bouquet_id -> date
    exclus_tournee: set[int]; exclus_lieu: set[tuple[int, int]]
    capacite: int = CAPACITE
@dataclass
class Affectation:
    emplacement_id: int; bouquet_id: int | None
    origine: str | None; origine_ordre: int | None; exception: str | None
@dataclass
class Chargement:
    demi_journee: str; avant_ordre: int; emporter: list[int]; deposer: list[int]
@dataclass
class Plan: affectations: list[Affectation]; chargements: list[Chargement]

def interdit(ctx: Contexte, slot: Slot, bouquet_id: int) -> str | None
    # 'deja_eu' | 'hors_saison' | 'couleur_evitee' | 'exclu_lieu' | 'exclu_tournee' | None
def proposer(ctx: Contexte) -> Plan
```

**Algorithme** (les tests ne le déterminent pas entièrement) :

```
pour chaque demi-journée, dans l'ordre des slots :
  nouveau chargement ; bord = [] (bouquets repris, encore sur le vélo)
  pour chaque slot :
    si verrou : bouquet = verrou
    sinon candidats_bord = bouquets de bord permis ici (interdit() is None)
          si candidats_bord : bouquet = meilleur score          -> origine 'repris'
          sinon             : bouquet = meilleur du stock permis -> origine 'atelier'
    si origine 'atelier' et le chargement courant compte déjà `capacite` bouquets emportés :
        clore le chargement (deposer = bord), stock += bord, bord = [], ouvrir un chargement à ce slot
    ajouter le bouquet au chargement (si atelier) ou le retirer de bord (si repris)
    si slot.en_place : bord.append(slot.en_place)
  fin de demi-journée : clore le chargement (deposer = bord), stock += bord
score = 2 × |couleurs ∩ aime| (plafonné à 4) + 3 si forme == forme_aimee
égalité : dernier_mouvement le plus ancien (absent = le plus ancien), puis id croissant
aucun candidat : prendre, parmi les bouquets bloqués seulement par 'deja_eu', celui à la
  derniere_pose la plus ancienne, exception='deja_eu' ; sinon bouquet_id=None, exception='aucun_candidat'
un bouquet n'est affecté qu'une fois par tournée ; les bouquets verrouillés sont réservés d'avance
  et ne sont jamais proposés à un autre slot
```

- [ ] **Step 1: Tests** (fabrique `ctx(...)` locale au fichier)

```python
def test_jamais_un_bouquet_eu_depuis_moins_de_12_mois():
    c = ctx(slots=[slot(1, lieu=1)], atelier={10, 11},
            derniere_pose={(1, 10): date(2026, 3, 1)}, jour=date(2027, 1, 6))
    assert proposer(c).affectations[0].bouquet_id == 11

def test_bouquet_eu_il_y_a_plus_de_365_jours_redevient_permis():
    c = ctx(slots=[slot(1, lieu=1)], atelier={10},
            derniere_pose={(1, 10): date(2025, 12, 1)}, jour=date(2027, 1, 6))
    assert interdit(c, c.slots[0], 10) is None

def test_reutilise_un_bouquet_repris_plus_tot():
    c = ctx(slots=[slot(1, lieu=1, en_place=20), slot(2, lieu=2, en_place=21)], atelier={10, 11})
    a = proposer(c).affectations[1]
    assert (a.bouquet_id, a.origine, a.origine_ordre) == (20, "repris", 1)

def test_noel_interdit_en_janvier_et_reste_sur_le_velo():
    c = ctx(slots=[slot(i, lieu=i, en_place=100 + i) for i in range(1, 8)],
            atelier=set(range(10, 20)), saisons={100 + i: "noel" for i in range(1, 8)},
            jour=date(2027, 1, 6))
    p = proposer(c)
    assert all(a.origine == "atelier" for a in p.affectations)
    assert [len(ch.emporter) for ch in p.chargements] == [5, 2]
    assert p.chargements[0].deposer == [101, 102, 103, 104, 105]

def test_capacite_jamais_depassee():
    c = ctx(slots=[slot(i, lieu=i) for i in range(1, 13)], atelier=set(range(10, 40)))
    assert all(len(ch.emporter) <= 5 for ch in proposer(c).chargements)

def test_couleur_evitee_interdite_et_gouts_departagent():
    c = ctx(slots=[slot(1, lieu=1, aime={"blanc"}, evite={"jaune"})], atelier={10, 11, 12},
            couleurs={10: {"jaune"}, 11: {"rose"}, 12: {"blanc"}})
    assert proposer(c).affectations[0].bouquet_id == 12

def test_verrou_respecte_et_bouquet_unique():
    c = ctx(slots=[slot(1, lieu=1, verrou=11), slot(2, lieu=2)], atelier={10, 11})
    ids = [a.bouquet_id for a in proposer(c).affectations]
    assert ids == [11, 10]

def test_chaque_demi_journee_repart_du_stock():
    c = ctx(slots=[slot(1, lieu=1, en_place=20, dj="matin"), slot(2, lieu=2, dj="aprem")], atelier={10, 11})
    p = proposer(c)
    assert [ch.demi_journee for ch in p.chargements] == ["matin", "aprem"]

def test_exception_deja_eu_quand_rien_d_autre():
    c = ctx(slots=[slot(1, lieu=1)], atelier={10}, derniere_pose={(1, 10): date(2026, 6, 1)},
            jour=date(2027, 1, 6))
    a = proposer(c).affectations[0]
    assert (a.bouquet_id, a.exception) == (10, "deja_eu")

def test_stock_vide_donne_aucun_candidat_sans_erreur():        # Review Focus 1
    a = proposer(ctx(slots=[slot(1, lieu=1)], atelier=set())).affectations[0]
    assert (a.bouquet_id, a.exception) == (None, "aucun_candidat")
```

- [ ] **Step 2:** `pytest tests/test_planner.py -v` → FAIL.
- [ ] **Step 3:** Implémenter `interdit` et `proposer` selon l'algorithme ci-dessus.
- [ ] **Step 4:** `pytest tests/test_planner.py -v` → 10 PASS.
- [ ] **Step 5:** Commit « calcul des propositions ».

---

### Task 3: Données de départ et écran « État des lieux »

**Files:** Move `data/normalise.py` → `seed/normalise.py`, `data/historique.json` → `seed/historique.json`. Create `seed/{lieux,bouquets_tags,etat_initial}.json`, `seed/seed.py`, `app/storage.py`, `app/routes/etat.py`, `app/templates/etat.html`, `tests/test_seed.py`, `tests/test_etat.py`

**Interfaces — Produces:** `seed.seed.charger(session, dossier_photos: Path | None) -> None` (idempotent) ; `storage.enregistrer(nom: str, contenu: bytes) -> str` (renvoie l'URL ou le chemin) ; `GET /` (état des lieux), `POST /etat/{emplacement_id}` (champ `numero` ou vide).

**Valeurs fixées :**

- Ordre et demi-journée — matin : Dessange République, CA Roquette, CA Nation, Mona Coiffure, CA Henri IV, CA Monge, CA Gobelins, CA Saint-Germain, Vog Saint Dominique, CA Félix Faure, Dessange Saint-Charles ; après-midi : Castalie, CA Saint-Cloud, Dessange Saint-Honoré, CA Mozart, CA Rémusat, Toni & Guy Passy, Salon Beaulieu, CA Pierre Demours, Le Courcelles Coiffure, Dessange Levallois.
- Castalie : type `autre`, trois emplacements avec les consignes de la feuille (hall ; accueil du 4e ; bureau de Thibault Lamarque).
- Levallois : `frequence = 2`. Tous les autres : 1.
- `aime`, `evite`, `forme_aimee` tirés de la colonne Commentaire (ex. Saint-Charles : `evite=[jaune]`, `aime=[rose]`, `forme_aimee=rond_360` ; Henri IV : `aime=[blanc]`) ; le texte d'origine reste dans `gouts_texte`.
- `bouquets_tags.json` : couleurs, forme et saison des 70 bouquets, lus sur les photos de `data/photos/` ; 62 à 70 en `noel`.
- Historique : 12 tournées clôturées, datées du 15 de chaque mois de décembre 2025 à octobre 2026, la 12e au 24 novembre 2026 ; un `Mouvement` `realise` par placement de `historique.json`.
- `etat_initial.json` (après le 24 novembre) : République 60, Mona 70, Henri IV 61, Monge 15, Gobelins 64, Saint-Germain 62, Vog 45, Félix Faure 66, Saint-Cloud 1, Saint-Honoré 63, Mozart 24, Rémusat 67, Beaulieu 68, Demours 69. Bouquets sans numéro créés avec `a_confirmer=True` : Noël à Roquette et à Nation, « violet et vert » à Passy, « automne » à Courcelles, bouquet inconnu à Saint-Charles, à Levallois et aux trois emplacements de Castalie. Tout autre bouquet : `atelier`.

- [ ] **Step 1: Tests**

```python
def test_seed_charge_tout(session):
    charger(session, None)
    assert session.query(Bouquet).filter(Bouquet.numero.isnot(None)).count() == 70
    assert session.query(Lieu).count() == 21 and session.query(Emplacement).count() == 23
    assert session.query(Tournee).filter_by(statut="cloturee").count() == 12
    assert session.query(Mouvement).filter_by(statut="realise").count() == 191

def test_seed_idempotent(session):
    charger(session, None); charger(session, None)
    assert session.query(Lieu).count() == 21

def test_etat_initial(session):
    charger(session, None)
    b = session.query(Bouquet).filter_by(numero=61).one()
    assert b.statut == "en_place" and b.emplacement.lieu.nom.endswith("Henri IV")
    assert session.query(Bouquet).filter_by(numero=30).one().statut == "atelier"

def test_etat_des_lieux_liste_dans_l_ordre(client_seede):
    html = client_seede.get("/").text
    assert html.index("Dessange République") < html.index("Camille Albane Roquette") < html.index("Castalie")
    assert "à confirmer" in html

def test_corriger_un_emplacement(client_seede, session):
    client_seede.post(f"/etat/{emplacement('Mozart')}", data={"numero": "30"})
    assert bouquet(30).statut == "en_place" and bouquet(24).statut == "atelier"
```

- [ ] **Step 2:** `pytest tests/test_seed.py tests/test_etat.py -v` → FAIL.
- [ ] **Step 3:** Rédiger les trois JSON (regarder les 70 photos pour les étiquettes), `seed.py`, `storage.py` (`PHOTO_BACKEND=local` écrit sous `app/static/photos/`), la route et le gabarit.
- [ ] **Step 4:** `pytest tests/test_seed.py tests/test_etat.py -v` → 5 PASS.
- [ ] **Step 5:** Commit « données de départ et état des lieux ».

---

### Task 4: Services de tournée (`app/services.py`)

**Files:** Create `app/services.py`, `tests/test_services.py`

**Interfaces — Consumes:** `planner.proposer`, `planner.interdit`, modèles. **Produces:**

```python
class TourneeOuverte(Exception): ...                      # une tournée non clôturée existe
def creer_tournee(session, jour: date) -> Tournee
def construire_contexte(session, tournee) -> Contexte
def replanifier(session, tournee) -> None                 # réécrit les Mouvement 'propose', garde les 'valide'
def valider(session, mouvement_id: int) -> None
def refuser(session, mouvement_id: int, motif: str) -> None   # 'pas_en_stock' | 'nexiste_plus' | 'ne_convient_pas'
@dataclass
class Choix: ok: bool; alerte: str | None; depuis: date | None   # alerte: 'inconnu' | 'pas_a_bord' | 'deja_eu'
def choisir(session, mouvement_id: int, numero: int, confirmer: bool = False) -> Choix
def retirer_arret(session, arret_id: int) -> None           # puis replanifier
def ajouter_arret(session, tournee, lieu_id: int) -> None    # en fin de sa demi-journée, puis replanifier
def deplacer_arret(session, arret_id: int, sens: int) -> None  # sens -1 ou +1, puis replanifier
def cloturer(session, tournee, corrections: dict[int, dict]) -> None  # {mouvement_id: {'pose': numero|None, 'repris': numero|None}}
```

Règles : `creer_tournee` prend les lieux actifs dont la dernière tournée servie remonte à au moins `frequence` tournées. `refuser` : `pas_en_stock` ajoute le bouquet à `tournee.exclus` ; `nexiste_plus` passe le bouquet en `retire` ; `ne_convient_pas` crée une `Exclusion` ; puis `replanifier`. `choisir` : `pas_a_bord` si le bouquet est en place chez un lieu servi après cet arrêt (bloquant) ; `deja_eu` renvoie `ok=False` tant que `confirmer` est faux ; si accepté, le mouvement est `valide` et le reste est replanifié. `cloturer` : applique les corrections, passe tout en `realise`, met à jour `statut` et `emplacement_id` de chaque bouquet (posé → en place ; repris ou prévu non posé → atelier), statut `cloturee` ; lève `ValueError` si la tournée est déjà clôturée ou si un même bouquet serait posé à deux endroits.

- [ ] **Step 1: Tests**

```python
def test_creer_tournee_janvier(seede):
    t = creer_tournee(seede, date(2027, 1, 6))
    assert t.numero == 13 and len(t.arrets) == 21
    assert all(m.bouquet_pose is None or m.bouquet_pose.saison != "noel" for m in mouvements(t))

def test_pas_de_seconde_tournee_ouverte(seede):                 # Review Focus 5
    creer_tournee(seede, date(2027, 1, 6))
    with pytest.raises(TourneeOuverte): creer_tournee(seede, date(2027, 2, 3))

def test_refus_pas_en_stock_exclut_pour_toute_la_tournee(seede):
    t = creer_tournee(seede, date(2027, 1, 6)); m = mouvements(t)[0]; refuse = m.bouquet_pose_id
    refuser(seede, m.id, "pas_en_stock")
    assert refuse not in {x.bouquet_pose_id for x in mouvements(t)}

def test_refus_ne_touche_pas_aux_arrets_valides(seede):
    t = creer_tournee(seede, date(2027, 1, 6)); m0, m1 = mouvements(t)[:2]; garde = m0.bouquet_pose_id
    valider(seede, m0.id); refuser(seede, m1.id, "ne_convient_pas")
    assert seede.get(Mouvement, m0.id).bouquet_pose_id == garde

def test_refus_en_serie_finit_par_aucun_candidat(seede):         # Review Focus 2
    t = creer_tournee(seede, date(2027, 1, 6)); m = mouvements(t)[0]
    for _ in range(80):
        if seede.get(Mouvement, m.id).bouquet_pose_id is None: break
        refuser(seede, m.id, "pas_en_stock")
    assert seede.get(Mouvement, m.id).exception == "aucun_candidat"

def test_choisir_par_numero(seede):
    t = creer_tournee(seede, date(2027, 1, 6)); m = mouvement_de(t, "Mozart")
    assert choisir(seede, m.id, 999).alerte == "inconnu"
    assert choisir(seede, m.id, 24).alerte == "deja_eu"          # Mozart a le 24 depuis novembre
    assert choisir(seede, m.id, 24, confirmer=True).ok
    assert choisir(seede, mouvement_de(t, "République").id, 67).alerte == "pas_a_bord"  # 67 est à Rémusat

def test_cloture_avec_correction(seede):                         # Review Focus 4
    t = creer_tournee(seede, date(2027, 1, 6)); m = mouvement_de(t, "Mozart"); prevu = m.bouquet_pose
    libre = bouquet_libre(seede, t)                              # à l'atelier et prévu nulle part
    cloturer(seede, t, {m.id: {"pose": libre.numero}})
    assert libre.statut == "en_place" and prevu.statut == "atelier" and bouquet(24).statut == "atelier"
    with pytest.raises(ValueError): cloturer(seede, t, {})
```

- [ ] **Step 2:** `pytest tests/test_services.py -v` → FAIL.
- [ ] **Step 3:** Implémenter `app/services.py`.
- [ ] **Step 4:** `pytest tests/test_services.py -v` → 7 PASS.
- [ ] **Step 5:** Commit « services de tournée ».

---

### Task 5: Préparer la tournée et swipe

**Files:** Create `app/routes/tournees.py`, `app/templates/{tournee,swipe}.html`, `app/static/swipe.js`, `tests/test_swipe.py`

**Interfaces — Produces:** `POST /tournees` (champ `date`) ; `GET /tournees/{id}` (liste des arrêts) ; `POST /arrets/{id}/retirer` ; `POST /tournees/{id}/arrets` (champ `lieu_id`) ; `POST /arrets/{id}/deplacer` (champ `sens`) ; `GET /tournees/{id}/swipe` (premier mouvement `propose`) ; `POST /mouvements/{id}/valider` ; `POST /mouvements/{id}/refuser` (champ `motif`) ; `POST /mouvements/{id}/choisir` (champs `numero`, `confirmer`). Chaque POST redirige vers le swipe ; quand il ne reste aucun `propose`, la tournée passe `validee` et redirige vers la feuille.

La carte affiche : rang « Arrêt n/N », nom du lieu, `gouts_texte`, photo (ou le nom du bouquet sans photo), numéro, provenance (« atelier » ou « repris à <lieu> »), bouquet à récupérer, et le cas échéant l'exception. `swipe.js` : glisser à droite envoie `valider`, à gauche ouvre les trois motifs ; deux boutons font la même chose sans geste.

- [ ] **Step 1: Tests**

```python
def test_parcours_complet(client_seede):
    r = client_seede.post("/tournees", data={"date": "2027-01-06"}, follow_redirects=True)
    assert "Arrêt 1/" in r.text and "Dessange République" in r.text
    for _ in range(40):
        if "/f/" in str(r.url) or "Feuille de route" in r.text: break
        r = client_seede.post(action_valider(r.text), follow_redirects=True)
    assert "Feuille de route tournée 13" in r.text

def test_refus_propose_un_autre_bouquet(client_seede):
    r = client_seede.post("/tournees", data={"date": "2027-01-06"}, follow_redirects=True)
    avant = numero_affiche(r.text)
    r = client_seede.post(action_refuser(r.text), data={"motif": "pas_en_stock"}, follow_redirects=True)
    assert numero_affiche(r.text) != avant and "Arrêt 1/" in r.text

def test_retirer_un_arret(client_seede):
    r = client_seede.post("/tournees", data={"date": "2027-01-06"}, follow_redirects=True)
    r = client_seede.post(action_retirer(page_tournee(client_seede), "Mona Coiffure"), follow_redirects=True)
    assert "Mona Coiffure" not in r.text and "20 arrêts" in r.text

def test_choix_deja_eu_demande_confirmation(client_seede): ...
    # poster numero=24 sur Mozart -> page contenant "déjà eu" et la date ; reposter avec confirmer=1 -> arrêt suivant
```

- [ ] **Step 2:** `pytest tests/test_swipe.py -v` → FAIL.
- [ ] **Step 3:** Écrire routes, gabarits et `swipe.js`.
- [ ] **Step 4:** `pytest tests/test_swipe.py -v` → 4 PASS.
- [ ] **Step 5:** Commit « préparation et swipe ».

---

### Task 6: Feuille de route (lien et PDF)

**Files:** Create `app/feuille.py`, `app/pdf.py`, `app/routes/feuille.py`, `app/templates/feuille.html`, `tests/test_feuille.py`

**Interfaces — Produces:**

```python
@dataclass
class LigneArret: lieu: str; adresse: str; consigne: str | None; amene: list[Bouquet]; recupere: list[Bouquet]; du_stock: bool
@dataclass
class Passage: avant_lieu: str; emporter: list[Bouquet]; deposer: list[Bouquet]
@dataclass
class DemiJournee: nom: str; passages: list[Passage]; arrets: list[LigneArret]
def construire(session, tournee) -> list[DemiJournee]
def pdf(session, tournee) -> bytes
```

Routes : `GET /f/{token}` (publique, lecture seule), `GET /f/{token}.pdf`. Titre : « Feuille de route tournée {numero} » puis la date en toutes lettres. En tête de chaque demi-journée : « Amène : N nouveaux bouquets » et les passages au stock. La check-list qualité et les deux numéros de téléphone sont repris mot pour mot de la feuille du 24 novembre (`app/templates/_checklist.html`).

- [ ] **Step 1: Tests**

```python
def test_feuille_publique_sans_connexion(anon_client, tournee_validee):
    r = anon_client.get(f"/f/{tournee_validee.token}")
    assert r.status_code == 200 and "MATIN" in r.text and "APRÈS-MIDI" in r.text
    assert "Check List contrôle qualité livraison" in r.text

def test_jeton_inconnu(anon_client):
    assert anon_client.get("/f/nimportequoi").status_code == 404

def test_plan_de_chargement_coherent(session, tournee_validee):
    for dj in construire(session, tournee_validee):
        assert all(len(p.emporter) <= 5 for p in dj.passages)
        assert sum(len(p.emporter) for p in dj.passages) == sum(1 for a in dj.arrets for _ in a.amene if a.du_stock)

def test_bouquet_sans_numero_ni_photo(anon_client, tournee_validee):   # Review Focus 3
    assert "Noël" in anon_client.get(f"/f/{tournee_validee.token}").text

def test_pdf(anon_client, tournee_validee):
    r = anon_client.get(f"/f/{tournee_validee.token}.pdf")
    assert r.headers["content-type"] == "application/pdf" and r.content[:4] == b"%PDF"
```

- [ ] **Step 2:** `pytest tests/test_feuille.py -v` → FAIL.
- [ ] **Step 3:** Implémenter `feuille.py`, `pdf.py` (photos en vignettes de 35 mm), la route et le gabarit.
- [ ] **Step 4:** `pytest tests/test_feuille.py -v` → 5 PASS.
- [ ] **Step 5:** Commit « feuille de route ».

---

### Task 7: Clôture et catalogue

**Files:** Create `app/routes/catalogue.py`, `app/templates/{cloture,catalogue}.html`, `tests/test_cloture.py`, `tests/test_catalogue.py`. Modify `app/routes/tournees.py`

**Interfaces — Produces:** `GET /tournees/{id}/cloture` (une ligne par mouvement, « fait comme prévu » coché par défaut, numéro posé et numéro repris modifiables) ; `POST /tournees/{id}/cloture` (appelle `services.cloturer`) ; `GET /catalogue` (grille : photo, numéro, étiquettes, position) ; `POST /catalogue` (fichier `photo`, `numero`, `couleurs`, `forme`, `saison`) ; `POST /catalogue/{id}` (modifier les étiquettes ou retirer).

- [ ] **Step 1: Tests**

```python
def test_cloture_par_defaut_ecrit_l_historique(client_seede, tournee_validee, session):
    client_seede.post(f"/tournees/{tournee_validee.id}/cloture", data={})
    assert session.get(Tournee, tournee_validee.id).statut == "cloturee"
    assert session.query(Mouvement).filter_by(statut="realise").count() > 191

def test_tournee_suivante_tient_compte_de_la_cloture(client_seede, tournee_validee, session):
    client_seede.post(f"/tournees/{tournee_validee.id}/cloture", data={})
    t2 = creer_tournee(session, date(2027, 2, 3))
    for m in mouvements(t2):
        assert interdit_par_historique(session, m) is False

def test_ajouter_un_bouquet(client_seede, session):
    r = client_seede.post("/catalogue", data={"numero": "71", "couleurs": "rose,blanc", "forme": "haut", "saison": "toutes"},
                          files={"photo": ("b.jpg", JPEG_1PX, "image/jpeg")}, follow_redirects=False)
    assert r.status_code == 303 and bouquet(71).statut == "atelier" and bouquet(71).photo

def test_numero_deja_pris_refuse(client_seede):
    r = client_seede.post("/catalogue", data={"numero": "12", "couleurs": "", "forme": "", "saison": "toutes"})
    assert r.status_code == 400 and "existe déjà" in r.text
```

- [ ] **Step 2:** `pytest tests/test_cloture.py tests/test_catalogue.py -v` → FAIL.
- [ ] **Step 3:** Écrire routes et gabarits.
- [ ] **Step 4:** `pytest -v` → toute la suite PASS.
- [ ] **Step 5:** Commit « clôture et catalogue ».

---

### Task 8: Mise en ligne

**Files:** Create `Procfile`, `railway.json`, `README.md`. Modify `app/storage.py` (mode `supabase`).

- [ ] **Step 1:** Annoncer à Romain le coût mensuel du projet Supabase et du service Railway ; attendre son accord.
- [ ] **Step 2:** Créer le dépôt GitHub privé `monsieurpaillard/tournee-coiffeurs` et pousser.
- [ ] **Step 3:** Créer le projet Supabase (région Europe), le bucket public `bouquets`, puis les tables par `Base.metadata.create_all`.
- [ ] **Step 4:** Créer le service Railway relié au dépôt, avec `DATABASE_URL`, `APP_PASSWORD`, `SECRET_KEY`, `PHOTO_BACKEND=supabase`, `SUPABASE_URL`, `SUPABASE_SERVICE_KEY`. Le mot de passe est choisi par Romain, jamais écrit dans le dépôt ni dans la conversation.
- [ ] **Step 5:** Lancer `python -m seed.seed --photos data/photos` contre la production.
- [ ] **Step 6: Vérification** — ouvrir l'URL Railway en 375 px : connexion, état des lieux avec photos, création d'une tournée d'essai au 6 janvier 2027, trois swipes, feuille et PDF. Supprimer la tournée d'essai.
- [ ] **Step 7:** Copier le dépôt dans `code/tournee-coiffeurs` sur le Mac Mini, donner l'URL à Romain, commit « mise en ligne ».
