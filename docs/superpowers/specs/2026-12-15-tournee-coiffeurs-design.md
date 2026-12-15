# Tournée coiffeurs — document de conception

15 décembre 2026 · Maison Amarante · à valider par Romain avant tout développement

## 1. Pourquoi

Chaque mois, Lauranne prépare à la main la feuille de route de la tournée vélo des coiffeurs : elle cherche dans le catalogue quel bouquet proposer à chaque salon sans lui redonner un bouquet déjà vu. Cela lui prend un temps fou, et le tableur ne protège pas des erreurs (6 doublons déjà survenus, écarts entre le tableur et la feuille).

L'appli doit produire cette feuille de route quasi seule : elle propose, Romain valide.

**Réussite** : la tournée du mercredi 6 janvier 2027 est préparée dans l'appli en moins de 15 minutes, sans doublon, et la feuille part au livreur sans retouche.

## 2. Objectifs, hors périmètre, à éviter

**Objectifs**

1. Proposer pour chaque arrêt un bouquet que le lieu n'a pas eu dans les 12 derniers mois.
2. Réutiliser au maximum les bouquets repris en route, pour que le livreur repasse le moins possible au stock (vélo : 5 bouquets au plus).
3. Laisser Romain accepter ou refuser chaque proposition d'un geste, façon Tinder.
4. Générer la feuille de route au format actuel, avec photos et plan de chargement.
5. Tenir l'historique à jour sans ressaisie : ce qui est réellement posé devient l'historique.

**Hors périmètre (v1)**

- Les autres tournées (hôtels, bureaux). Seuls les arrêts de la tournée coiffeurs sont gérés, Castalie compris puisqu'il est sur le parcours.
- Le réordonnancement géographique des arrêts : l'ordre actuel est repris tel quel, modifiable à la main.
- La validation en direct par le livreur (il reçoit une feuille en lecture seule).
- Tout lien avec l'appli Maison Amarante existante, Airtable, Pennylane ou la facturation.
- L'étiquetage automatique par IA des nouveaux bouquets ajoutés dans l'appli (saisie manuelle en trois champs).

**À éviter absolument**

- Proposer un doublon.
- Produire un plan que le vélo ne peut pas porter.
- Une appli qui demande plus d'entretien que le tableur.
- Un historique qui diverge de la réalité quand un bouquet est changé à la dernière minute.

## 3. Approches envisagées

| Approche | Avantage | Limite | Décision |
|---|---|---|---|
| A. Appli web dédiée, avec sa propre base | Faite pour ce besoin, données propres dès le départ | Une appli de plus | **Retenue** (choix de Romain) |
| B. Fonctionnalité dans l'appli Maison Amarante existante | Une seule appli sur le téléphone | Sa base ne contient ni les salons, ni l'historique, ni les bouquets 29 à 70, et elle est mêlée de données de test | Écartée par Romain |
| C. Garder le tableur et faire générer la feuille chaque mois par Claude | Rien à construire | Pas de swipe, pas de suivi du stock, historique toujours manuel | Écartée : ne supprime pas la ressaisie |

## 4. Ce que voit Romain

Appli web sur téléphone, installable sur l'écran d'accueil, protégée par un mot de passe unique (Romain et Lauranne).

### Écran 1 — État des lieux

Liste des lieux dans l'ordre de passage, avec le bouquet actuellement en place (photo, numéro). Chaque ligne est modifiable. À la première ouverture, les lignes incertaines sont signalées « à confirmer ».

### Écran 2 — Préparer la tournée

Romain choisit la date. L'appli reprend les lieux actifs dans l'ordre, coupe matin / après-midi comme aujourd'hui, et calcule une proposition complète. Il peut retirer un arrêt, en ajouter un ou changer l'ordre avant de valider.

### Écran 3 — Validation par swipe

Un arrêt à la fois :

```
 Arrêt 5/21 · Camille Albane Henri IV
 Goûts : aime le blanc
 ┌──────────────────────┐
 │                      │
 │     [photo]          │
 │     Bouquet 44       │
 │                      │
 └──────────────────────┘
 Vient de : repris à Mona (arrêt 4)
 Récupère ici : bouquet 61
   ←  refuser        valider  →
```

- **À droite** : validé, arrêt suivant.
- **À gauche** : un motif à choisir, puis l'appli propose un autre bouquet.
  - « Pas en stock cette fois » : écarté pour toute cette tournée.
  - « N'existe plus » : retiré définitivement du catalogue.
  - « Ne convient pas à ce salon » : plus jamais proposé à ce salon.
- Les arrêts déjà validés ne bougent plus ; la suite est recalculée après chaque refus.
- **Choix par numéro** : à tout moment, Romain peut écarter la proposition et taper un numéro de bouquet (ou le choisir dans le catalogue). L'appli affiche sa photo et vérifie le choix avant de l'accepter :
  - si ce salon a déjà eu ce bouquet dans les 12 derniers mois, elle l'indique avec la date et demande confirmation ;
  - si le bouquet est encore chez un autre salon qui n'est servi que plus tard dans la tournée, elle le signale : il ne peut pas être à bord à cet arrêt ;
  - si le bouquet était prévu pour un autre arrêt, cet arrêt reçoit une nouvelle proposition.

### Écran 4 — Feuille de route

Même structure que la feuille actuelle : titre et date, matin puis après-midi, pour chaque arrêt « amène » (avec photo) et « récupère », consignes d'accès (Castalie), puis la check-list qualité et les numéros à appeler, repris tels quels.

Ajouts :

- **Plan de chargement** en tête de chaque demi-journée : bouquets à emporter au départ, et à quel arrêt repasser au stock, avec quoi déposer et quoi reprendre.
- Les bouquets venant de l'atelier restent en gras, comme aujourd'hui.

Deux sorties : un lien en lecture seule à envoyer au livreur (adresse non devinable, sans mot de passe) et un PDF.

### Écran 5 — Clôture

Après la tournée, Romain parcourt les arrêts : « fait comme prévu » par défaut, ou il corrige le bouquet réellement posé ou repris. La clôture écrit l'historique et met à jour la position de chaque bouquet.

### Catalogue

Grille des bouquets avec photo, numéro, étiquettes et position (chez un salon, à l'atelier, retiré). Bouton « ajouter un bouquet » : photo prise au téléphone, numéro, couleurs, forme, saison.

## 5. Règles de proposition

Par ordre de priorité :

1. **Interdits** (jamais enfreints)
   - Bouquet eu par ce lieu dans les 12 derniers mois.
   - Bouquet hors saison (un bouquet de Noël n'est proposé qu'en novembre et décembre).
   - Couleur ou bouquet explicitement refusé par le salon (« pas de jaune »).
   - Plus de 5 bouquets sur le vélo.
2. **Moins de retours au stock** : à chaque arrêt, préférer un bouquet déjà à bord repris plus tôt, tant qu'il respecte les interdits.
3. **Goûts du salon** : couleurs et formes aimées départagent les candidats.
4. **Ancienneté** : à égalité, le bouquet sorti de l'atelier depuis le plus longtemps.

Cas particuliers :

- Si aucun bouquet ne respecte les interdits, l'appli le dit et propose celui que le salon a eu il y a le plus longtemps, signalé comme exception.
- Un bouquet repris qui ne peut être reposé nulle part (Noël en janvier, par exemple) occupe une place sur le vélo jusqu'au prochain passage au stock. En janvier, cela impose 4 à 5 chargements, quelle que soit l'optimisation.
- Fréquence par lieu : un salon peut n'être servi qu'une tournée sur deux (Levallois).
- Castalie compte trois emplacements, chacun avec sa consigne.

## 6. Données de départ

| Donnée | Source | Volume |
|---|---|---|
| Bouquets numérotés | Catalogue Coiffeur (Google Sheets) | 70, tous avec photo (déjà récupérées) |
| Étiquettes des bouquets (couleurs, forme, saison) | Lues sur les photos au chargement | 70 ; les 62 à 70 sont marqués Noël |
| Lieux | Onglet « Listing coiffeurs à livrer » + feuille de route | 20 salons + Castalie |
| Goûts des salons | Colonne Commentaire du listing | 13 salons renseignés |
| Historique | Onglet « Catalogue et tournées » | 191 placements sur 12 tournées, noms de salons unifiés |
| Position actuelle des bouquets | Feuille du 24 novembre 2026 | À confirmer à l'écran « État des lieux » |

Hypothèses prises, à corriger si besoin :

- Les 12 colonnes du tableur sont les tournées 1 à 12, une par mois de décembre 2025 à novembre 2026.
- Les bouquets non numérotés (« automne », « violet et vert », « rose fuchsia », Noël) sont créés sans photo, à compléter dans l'appli.
- Tout bouquet qui n'est pas chez un salon est supposé à l'atelier jusqu'à preuve du contraire (c'est le swipe « pas en stock » qui corrige).
- Adresses contradictoires dans le tableur (République au 4 ou au 6, Levallois au 31 ou au 128) : la version du listing est reprise, modifiable.

## 7. Technique (choix du concepteur, pas de Romain)

- Données et photos : Supabase (base Postgres et stockage de fichiers).
- Hébergement : Railway.
- Code : dépôt GitHub privé `tournee-coiffeurs`, copie de travail dans `code/tournee-coiffeurs` sur le Mac Mini.
- Le calcul des propositions est un module isolé, couvert par des tests automatiques (aucun doublon, capacité jamais dépassée, arrêts validés jamais modifiés).

La création du projet Supabase et du service Railway peut être payante : le prix sera annoncé et attendra l'accord de Romain.

## 8. Laissé au développeur

- Langage et framework, tant que l'appli tourne sur Railway et se teste depuis le téléphone.
- Méthode de calcul (glouton avec anticipation ou recherche exhaustive : 21 arrêts, c'est petit).
- Mode de génération du PDF.
- Mise en page exacte des écrans, dans l'esprit sobre de la feuille actuelle.

## 9. Ordre de livraison

1. Base chargée (bouquets, photos, lieux, historique) et écran « État des lieux ».
2. Calcul des propositions et swipe.
3. Feuille de route (lien et PDF).
4. Clôture et catalogue.

Échéance : utilisable avant la tournée du 6 janvier 2027.
