"""Tables de l'appli."""
from __future__ import annotations

import datetime as dt

from sqlalchemy import JSON, Boolean, Date, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from coiffeurs.db import Base

COULEURS = ["blanc", "rose", "rouge", "orange", "jaune", "violet", "vert", "bleu"]
FORMES = ["rond_360", "haut", "touffu", "graphique"]
SAISONS = ["toutes", "noel", "automne", "printemps_ete"]
LIBELLES_FORME = {"rond_360": "rond 360", "haut": "haut", "touffu": "touffu", "graphique": "graphique"}
LIBELLES_SAISON = {"toutes": "toute saison", "noel": "Noël", "automne": "automne", "printemps_ete": "printemps-été"}


class Lieu(Base):
    __tablename__ = "lieux"
    id: Mapped[int] = mapped_column(primary_key=True)
    nom: Mapped[str] = mapped_column(String(120), unique=True)
    type: Mapped[str] = mapped_column(String(10), default="salon")  # salon | autre
    adresse: Mapped[str] = mapped_column(String(200), default="")
    ville: Mapped[str] = mapped_column(String(80), default="")
    client_final: Mapped[str] = mapped_column(String(120), default="")
    gouts_texte: Mapped[str] = mapped_column(Text, default="")
    aime: Mapped[list] = mapped_column(JSON, default=list)
    evite: Mapped[list] = mapped_column(JSON, default=list)
    forme_aimee: Mapped[str | None] = mapped_column(String(20), nullable=True)
    frequence: Mapped[int] = mapped_column(Integer, default=1)
    ordre: Mapped[int] = mapped_column(Integer, default=0)
    demi_journee: Mapped[str] = mapped_column(String(10), default="matin")  # matin | aprem
    actif: Mapped[bool] = mapped_column(Boolean, default=True)
    emplacements: Mapped[list["Emplacement"]] = relationship(back_populates="lieu", order_by="Emplacement.id")


class Emplacement(Base):
    __tablename__ = "emplacements"
    id: Mapped[int] = mapped_column(primary_key=True)
    lieu_id: Mapped[int] = mapped_column(ForeignKey("lieux.id"))
    libelle: Mapped[str] = mapped_column(String(120), default="")
    consigne: Mapped[str] = mapped_column(Text, default="")
    lieu: Mapped[Lieu] = relationship(back_populates="emplacements")
    bouquets: Mapped[list["Bouquet"]] = relationship(back_populates="emplacement")


class Bouquet(Base):
    __tablename__ = "bouquets"
    id: Mapped[int] = mapped_column(primary_key=True)
    numero: Mapped[int | None] = mapped_column(Integer, unique=True, nullable=True)
    nom: Mapped[str] = mapped_column(String(120), default="")
    photo: Mapped[str] = mapped_column(String(400), default="")
    couleurs: Mapped[list] = mapped_column(JSON, default=list)
    forme: Mapped[str | None] = mapped_column(String(20), nullable=True)
    saison: Mapped[str] = mapped_column(String(20), default="toutes")
    statut: Mapped[str] = mapped_column(String(10), default="atelier")  # atelier | en_place | retire
    emplacement_id: Mapped[int | None] = mapped_column(ForeignKey("emplacements.id"), nullable=True)
    a_confirmer: Mapped[bool] = mapped_column(Boolean, default=False)
    emplacement: Mapped[Emplacement | None] = relationship(back_populates="bouquets")

    @property
    def libelle(self) -> str:
        if self.numero is not None:
            return f"Bouquet {self.numero}"
        return self.nom or "Bouquet sans numéro"


class Tournee(Base):
    __tablename__ = "tournees"
    id: Mapped[int] = mapped_column(primary_key=True)
    numero: Mapped[int] = mapped_column(Integer)
    date: Mapped[dt.date] = mapped_column(Date)
    statut: Mapped[str] = mapped_column(String(10), default="brouillon")  # brouillon | validee | cloturee
    token: Mapped[str] = mapped_column(String(40), unique=True)
    chargements: Mapped[list] = mapped_column(JSON, default=list)
    exclus: Mapped[list] = mapped_column(JSON, default=list)
    arrets: Mapped[list["Arret"]] = relationship(
        back_populates="tournee", order_by="Arret.ordre", cascade="all, delete-orphan"
    )


class Arret(Base):
    __tablename__ = "arrets"
    id: Mapped[int] = mapped_column(primary_key=True)
    tournee_id: Mapped[int] = mapped_column(ForeignKey("tournees.id"))
    lieu_id: Mapped[int] = mapped_column(ForeignKey("lieux.id"))
    ordre: Mapped[int] = mapped_column(Integer)
    demi_journee: Mapped[str] = mapped_column(String(10), default="matin")
    tournee: Mapped[Tournee] = relationship(back_populates="arrets")
    lieu: Mapped[Lieu] = relationship()
    mouvements: Mapped[list["Mouvement"]] = relationship(
        back_populates="arret", order_by="Mouvement.emplacement_id", cascade="all, delete-orphan"
    )


class Mouvement(Base):
    __tablename__ = "mouvements"
    id: Mapped[int] = mapped_column(primary_key=True)
    arret_id: Mapped[int] = mapped_column(ForeignKey("arrets.id"))
    emplacement_id: Mapped[int] = mapped_column(ForeignKey("emplacements.id"))
    bouquet_repris_id: Mapped[int | None] = mapped_column(ForeignKey("bouquets.id"), nullable=True)
    bouquet_pose_id: Mapped[int | None] = mapped_column(ForeignKey("bouquets.id"), nullable=True)
    origine: Mapped[str | None] = mapped_column(String(10), nullable=True)  # atelier | repris
    origine_arret_ordre: Mapped[int | None] = mapped_column(Integer, nullable=True)
    statut: Mapped[str] = mapped_column(String(10), default="propose")  # propose | valide | realise
    exception: Mapped[str | None] = mapped_column(String(20), nullable=True)
    note: Mapped[str] = mapped_column(Text, default="")
    arret: Mapped[Arret] = relationship(back_populates="mouvements")
    emplacement: Mapped[Emplacement] = relationship()
    bouquet_repris: Mapped[Bouquet | None] = relationship(foreign_keys=[bouquet_repris_id])
    bouquet_pose: Mapped[Bouquet | None] = relationship(foreign_keys=[bouquet_pose_id])


class Exclusion(Base):
    __tablename__ = "exclusions"
    id: Mapped[int] = mapped_column(primary_key=True)
    lieu_id: Mapped[int] = mapped_column(ForeignKey("lieux.id"))
    bouquet_id: Mapped[int] = mapped_column(ForeignKey("bouquets.id"))
