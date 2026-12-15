from coiffeurs.models import Bouquet, Emplacement, Lieu, Mouvement


def bouquet(session, numero):
    session.expire_all()
    return session.query(Bouquet).filter_by(numero=numero).one()


def lieu(session, fragment):
    return session.query(Lieu).filter(Lieu.nom.contains(fragment)).one()


def emplacement(session, fragment):
    return lieu(session, fragment).emplacements[0].id


def mouvements(session, tournee):
    session.expire_all()
    return [m for a in tournee.arrets for m in a.mouvements]


def mouvement_de(session, tournee, fragment):
    return next(m for m in mouvements(session, tournee) if fragment in m.arret.lieu.nom)


def bouquet_libre(session, tournee):
    """Un bouquet numéroté à l'atelier, toute saison, prévu nulle part dans la tournée."""
    prevus = {m.bouquet_pose_id for m in mouvements(session, tournee)}
    return next(b for b in session.query(Bouquet).filter_by(statut="atelier", saison="toutes").order_by(Bouquet.numero.desc())
                if b.numero is not None and b.id not in prevus)
