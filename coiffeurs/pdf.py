"""PDF de la feuille de route."""
from __future__ import annotations

import io
from pathlib import Path

import httpx
from fpdf import FPDF
from PIL import Image

from coiffeurs import feuille, storage, texte

STATIC = Path(__file__).parent / "static"
POLICES = STATIC / "fonts"
_cache: dict[str, bytes | None] = {}


def _photo(adresse: str) -> io.BytesIO | None:
    """Vignette JPEG de la photo, ou None si elle est introuvable."""
    if not adresse:
        return None
    if adresse not in _cache:
        try:
            if adresse.startswith("/photos/"):
                brut = (storage.DOSSIER_LOCAL / adresse[len("/photos/"):]).read_bytes()
            elif adresse.startswith("/static/"):
                brut = (STATIC / adresse[len("/static/"):]).read_bytes()
            else:
                r = httpx.get(adresse, timeout=15)
                r.raise_for_status()
                brut = r.content
            im = Image.open(io.BytesIO(brut)).convert("RGB")
            im.thumbnail((360, 480))
            sortie = io.BytesIO()
            im.save(sortie, "JPEG", quality=78)
            _cache[adresse] = sortie.getvalue()
        except Exception:
            _cache[adresse] = None
    return io.BytesIO(_cache[adresse]) if _cache[adresse] else None


def _noms(bouquets) -> str:
    return ", ".join(b.libelle for b in bouquets) or "rien"


def pdf(session, tournee) -> bytes:
    doc = FPDF(format="A4")
    doc.set_auto_page_break(True, margin=14)
    doc.set_margins(14, 14, 14)
    doc.add_font("dv", "", str(POLICES / "DejaVuSans.ttf"))
    doc.add_font("dv", "B", str(POLICES / "DejaVuSans-Bold.ttf"))
    largeur = doc.w - 28

    def ecrire(txt, gras=False, taille=10, haut=5.2, gauche=14):
        doc.set_font("dv", "B" if gras else "", taille)
        doc.set_x(gauche)
        doc.multi_cell(doc.w - 14 - gauche, haut, txt, new_x="LMARGIN", new_y="NEXT")

    doc.add_page()
    ecrire(f"Feuille de route tournée {tournee.numero}", gras=True, taille=17, haut=9)
    ecrire(texte.date_fr(tournee.date), taille=12, haut=7)
    if tournee.statut == "brouillon":
        ecrire("Brouillon : la tournée n'est pas encore entièrement validée.", gras=True)

    for dj in feuille.construire(session, tournee):
        doc.ln(4)
        ecrire(dj.nom, gras=True, taille=13, haut=8)
        for p in dj.passages:
            if p.depart:
                ecrire(f"{feuille.titre_amene(len(p.emporter))} — {_noms(p.emporter)}", gras=True)
        ecrire(f"Ramène au bureau en fin de demi-journée : {_noms(dj.retour)}")
        for a in dj.arrets:
            if doc.get_y() > doc.h - 62:
                doc.add_page()
            if a.passage:
                doc.ln(2)
                ecrire(f"↻ Repasser au stock avant {a.lieu} : déposer {_noms(a.passage.deposer)} ; "
                       f"emporter {_noms(a.passage.emporter)}", gras=True)
            doc.ln(3)
            ecrire(f"{a.ordre}. {a.lieu}", gras=True, taille=11, haut=6)
            if a.adresse:
                ecrire(a.adresse, taille=9, haut=4.6)
            for l in a.lignes:
                if doc.get_y() > doc.h - 52:
                    doc.add_page()
                y0 = doc.get_y() + 1
                image = _photo(l.amene.photo) if l.amene else None
                gauche = 14
                if image is not None:
                    doc.image(image, x=14, y=y0, w=26.25, h=35)
                    gauche = 44
                doc.set_y(y0)
                if l.emplacement:
                    ecrire(l.emplacement, gras=True, taille=9, gauche=gauche)
                if l.consigne:
                    ecrire(l.consigne, taille=9, haut=4.6, gauche=gauche)
                if l.laisse:
                    ecrire("Laisser le bouquet en place.", gauche=gauche)
                else:
                    if l.amene:
                        ecrire(f"Amène {l.amene.libelle} ({l.provenance})", gras=l.du_stock, gauche=gauche)
                    else:
                        ecrire("Aucun bouquet à poser.", gauche=gauche)
                    ecrire(f"Récupère {l.recupere.libelle if l.recupere else 'rien'}", gauche=gauche)
                if image is not None:
                    doc.set_y(max(doc.get_y(), y0 + 36))

    doc.add_page()
    ecrire("Check List contrôle qualité livraison", gras=True, taille=13, haut=8)
    ecrire(feuille.INTRO_QUALITE[0], gras=True)
    ecrire(feuille.INTRO_QUALITE[1], gras=True)
    doc.ln(2)
    ecrire("Petit rappel liminaire :", gras=True)
    ecrire(feuille.RAPPEL[0])
    for ligne in feuille.RAPPEL[1]:
        ecrire(f"- {ligne}", gauche=18)
    doc.ln(2)
    ecrire(feuille.AVANT_CLIENT, gras=True)
    for titre, lignes in feuille.CHECKLIST:
        doc.ln(2)
        ecrire(titre, gras=True, taille=11, haut=6)
        for ligne in lignes:
            ecrire(ligne, gras=not ligne.startswith(("☐", "✔")))
    doc.ln(3)
    contacts = feuille.contacts()
    if contacts:
        ecrire("Numéros à contacter en cours de tournée pour toute question :", gras=True)
        for nom, numero in contacts:
            ecrire(f"{nom} {numero}")
    return bytes(doc.output())
