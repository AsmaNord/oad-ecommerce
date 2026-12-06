# -*- coding: utf-8 -*-
"""
Mini-OAD (Outil d'Aide à la Décision) pour un site e-commerce.
Inspiré de l'article SETIT 2005 (Selmoune, Boukhedouma, Alimazighi).

Python pur : aucune bibliothèque externe (ni pandas, ni numpy).
Les données sont écrites en dur (hardcoding) :
  - 2 magasins de données (schémas en étoile) : VENTES et VISITES
  - Module 1 : analyse multidimensionnelle (OLAP)
  - Module 2 : data mining = algorithme de groupage (k-means) codé à la main

Lancement :  python oad_mini.py          (menu interactif)
             python oad_mini.py demo     (démonstration complète)
"""
import math
import random
import sys

# ======================================================================
# 1. DONNÉES EN DUR  (tables de dimensions + tables de faits)
# ======================================================================

# Dimension Client : NumCli -> (NomCli, VilleCli, RegionCli, PaysCli)
CLIENTS = {
    1: ("Anna Rock", "Alger", "Centre", "Algérie"),
    2: ("Karim Benali", "Oran", "Ouest", "Algérie"),
    3: ("Lina Haddad", "Blida", "Centre", "Algérie"),
    4: ("Yacine Meziane", "Oran", "Ouest", "Algérie"),
    5: ("Sara Toumi", "Constantine", "Est", "Algérie"),
    6: ("Omar Cherif", "Alger", "Centre", "Algérie"),
    7: ("Nadia Brahimi", "Tlemcen", "Ouest", "Algérie"),
    8: ("Samir Ziani", "Annaba", "Est", "Algérie"),
    9: ("Imane Khelifi", "Oran", "Ouest", "Algérie"),
    10: ("Rachid Amrani", "Sétif", "Est", "Algérie"),
    11: ("Meriem Saidi", "Alger", "Centre", "Algérie"),
    12: ("Walid Boudiaf", "Blida", "Centre", "Algérie"),
}

# Dimension Produit : NumPro -> (Type, Categorie, PrixUnite en DA)
PRODUITS = {
    1: ("Laptop", "Informatique", 90000),
    2: ("Souris", "Informatique", 2000),
    3: ("Clavier", "Informatique", 3500),
    4: ("Ecran", "Informatique", 25000),
    5: ("Television", "Electronique", 60000),
    6: ("Enceinte", "Electronique", 12000),
    7: ("Casque", "Electronique", 8000),
    8: ("Appareil photo", "Electronique", 45000),
    9: ("Smartphone", "Telephonie", 55000),
    10: ("Chargeur", "Telephonie", 2500),
    11: ("Coque", "Telephonie", 1500),
    12: ("Tablette", "Telephonie", 40000),
}

# Dimension Fournisseur : NumFou -> (NomFou, VilleFou, RegionFou, PaysFou)
FOURNISSEURS = {
    1: ("TechDZ", "Oran", "Ouest", "Algérie"),
    2: ("ElecPlus", "Alger", "Centre", "Algérie"),
    3: ("MobiStore", "Constantine", "Est", "Algérie"),
}

# Dimension Page : NumPage -> (TypePage, CategoriePage)
PAGES = {
    1: ("Accueil", "General"),
    2: ("Catalogue", "Informatique"),
    3: ("Catalogue", "Electronique"),
    4: ("Catalogue", "Telephonie"),
    5: ("Panier", "General"),
}

# Table de faits VENTE : (NumCli, NumPro, NumFou, Jour, Quantite)
# PrixTotal = Quantite * PrixUnite (calculé au chargement)
VENTES = [
    (1, 1, 1, "2025-01-12", 1), (1, 2, 1, "2025-02-03", 3),
    (1, 3, 1, "2025-05-20", 2), (1, 4, 1, "2025-09-08", 1),
    (2, 1, 1, "2025-02-17", 2), (2, 4, 1, "2025-04-02", 2),
    (2, 2, 1, "2025-07-11", 4), (2, 7, 2, "2025-10-05", 1),
    (3, 3, 1, "2025-03-09", 3), (3, 2, 1, "2025-06-23", 2),
    (3, 1, 1, "2025-11-15", 1),
    (4, 4, 1, "2025-01-28", 2), (4, 1, 1, "2025-08-30", 2),
    (4, 3, 1, "2025-12-01", 1), (4, 10, 3, "2025-12-10", 1),
    (5, 5, 2, "2025-01-19", 1), (5, 6, 2, "2025-03-14", 2),
    (5, 7, 2, "2025-06-06", 3),
    (6, 8, 2, "2025-02-22", 1), (6, 5, 2, "2025-05-11", 2),
    (6, 6, 2, "2025-09-19", 2), (6, 2, 1, "2025-09-25", 1),
    (7, 7, 2, "2025-04-18", 4), (7, 6, 2, "2025-07-29", 2),
    (7, 5, 2, "2025-10-21", 1),
    (8, 5, 2, "2025-03-03", 2), (8, 8, 2, "2025-08-08", 1),
    (8, 7, 2, "2025-11-27", 2), (8, 11, 3, "2025-12-02", 2),
    (9, 9, 3, "2025-01-05", 1), (9, 10, 3, "2025-01-05", 3),
    (9, 11, 3, "2025-04-25", 4),
    (10, 12, 3, "2025-02-09", 1), (10, 9, 3, "2025-06-17", 1),
    (10, 10, 3, "2025-06-17", 2), (10, 3, 1, "2025-10-12", 1),
    (11, 11, 3, "2025-03-21", 5), (11, 10, 3, "2025-05-30", 3),
    (11, 9, 3, "2025-09-02", 1),
    (12, 9, 3, "2025-04-07", 2), (12, 12, 3, "2025-07-15", 1),
    (12, 11, 3, "2025-11-09", 3), (12, 6, 2, "2025-12-05", 1),
]

# Table de faits VISITE : (NumCli, NumPage, Jour, Duree en secondes)
VISITES = [
    (1, 1, "2025-01-12", 30), (1, 2, "2025-01-12", 240), (1, 5, "2025-01-12", 60),
    (2, 2, "2025-02-17", 300), (2, 2, "2025-04-02", 180), (2, 5, "2025-04-02", 45),
    (3, 1, "2025-03-09", 20), (3, 2, "2025-03-09", 150),
    (4, 2, "2025-01-28", 200), (4, 2, "2025-08-30", 260), (4, 5, "2025-08-30", 50),
    (5, 3, "2025-01-19", 280), (5, 3, "2025-03-14", 190), (5, 5, "2025-03-14", 40),
    (6, 3, "2025-02-22", 220), (6, 1, "2025-05-11", 25),
    (7, 3, "2025-04-18", 310), (7, 3, "2025-07-29", 170), (7, 5, "2025-07-29", 55),
    (8, 3, "2025-03-03", 150),
    (9, 4, "2025-01-05", 400), (9, 4, "2025-04-25", 260),
    (9, 5, "2025-04-25", 70), (9, 1, "2025-04-25", 15),
    (10, 4, "2025-02-09", 330), (10, 4, "2025-06-17", 210),
    (11, 4, "2025-03-21", 380), (11, 4, "2025-05-30", 140), (11, 5, "2025-05-30", 65),
    (12, 4, "2025-04-07", 290), (12, 1, "2025-07-15", 35),
]

CATEGORIES = ["Informatique", "Electronique", "Telephonie"]


# ======================================================================
# 2. ENTREPÔT : construction des magasins (jointure en étoile)
# ======================================================================

def niveaux_temps(jour):
    """Dimension Temps : Jour -> Mois -> Trimestre -> Semestre -> An."""
    an, mois, _ = (int(x) for x in jour.split("-"))
    return {
        "Jour": jour,
        "Mois": "%d-%02d" % (an, mois),
        "Trimestre": "%d-T%d" % (an, (mois - 1) // 3 + 1),
        "Semestre": "%d-S%d" % (an, (mois - 1) // 6 + 1),
        "An": str(an),
    }


def attributs_client(num):
    nom, ville, region, pays = CLIENTS[num]
    return {"NumCli": num, "NomCli": nom, "VilleCli": ville,
            "RegionCli": region, "PaysCli": pays}


def construire_magasin_ventes():
    """Fait VENTE joint aux dimensions Client, Produit, Fournisseur, Temps."""
    magasin = []
    for num_cli, num_pro, num_fou, jour, qte in VENTES:
        type_, categorie, prix = PRODUITS[num_pro]
        nom_f, ville_f, region_f, pays_f = FOURNISSEURS[num_fou]
        ligne = attributs_client(num_cli)
        ligne.update({
            "NumPro": num_pro, "Type": type_, "Categorie": categorie,
            "NomFou": nom_f, "VilleFou": ville_f,
            "RegionFou": region_f, "PaysFou": pays_f,
            "Quantite": qte, "PrixTotal": qte * prix,
        })
        ligne.update(niveaux_temps(jour))
        magasin.append(ligne)
    return magasin


def construire_magasin_visites():
    """Fait VISITE joint aux dimensions Client, Page, Temps."""
    magasin = []
    for num_cli, num_page, jour, duree in VISITES:
        type_page, cat_page = PAGES[num_page]
        ligne = attributs_client(num_cli)
        ligne.update({
            "NumPage": num_page, "TypePage": type_page,
            "CategoriePage": cat_page, "Duree": duree, "NbVisites": 1,
        })
        ligne.update(niveaux_temps(jour))
        magasin.append(ligne)
    return magasin


# ======================================================================
# 3. MODULE 1 : ANALYSE MULTIDIMENSIONNELLE (OLAP)
# ======================================================================

def agreger(faits, axes, mesure):
    """Somme de la mesure, groupée selon les attributs 'axes'.
    Roll-up = prendre un attribut plus grossier (Mois -> Trimestre).
    Drill-down = prendre un attribut plus fin (Trimestre -> Mois)."""
    resultat = {}
    for f in faits:
        cle = tuple(f[a] for a in axes)
        resultat[cle] = resultat.get(cle, 0) + f[mesure]
    return resultat


def coupe(faits, **conditions):
    """Slice / dice : ne garde que les faits vérifiant les conditions."""
    return [f for f in faits if all(f[a] == v for a, v in conditions.items())]


def afficher_pivot(faits, ligne, colonne, mesure):
    """Affiche le cube en 2D. Rotation = échanger 'ligne' et 'colonne'."""
    agg = agreger(faits, [ligne, colonne], mesure)
    lignes = sorted({k[0] for k in agg}, key=str)
    colonnes = sorted({k[1] for k in agg}, key=str)
    w0 = max(len(str(x)) for x in lignes + [ligne + " \\ " + colonne]) + 2
    wc = max(len(str(x)) for x in colonnes + ["Somme", "999999999"]) + 2

    print("SUM(%s)  lignes=%s  colonnes=%s" % (mesure, ligne, colonne))
    print(str(ligne + " \\ " + colonne).ljust(w0)
          + "".join(str(c).rjust(wc) for c in colonnes) + "Somme".rjust(wc))
    totaux_col = {c: 0 for c in colonnes}
    for l in lignes:
        total_ligne = 0
        morceaux = []
        for c in colonnes:
            v = agg.get((l, c), 0)
            total_ligne += v
            totaux_col[c] += v
            morceaux.append((str(v) if v else "-").rjust(wc))
        print(str(l).ljust(w0) + "".join(morceaux) + str(total_ligne).rjust(wc))
    print("Somme".ljust(w0)
          + "".join(str(totaux_col[c]).rjust(wc) for c in colonnes)
          + str(sum(totaux_col.values())).rjust(wc))
    print()


# ======================================================================
# 4. MODULE 2 : DATA MINING - ALGORITHME DE GROUPAGE (comme l'article)
# ======================================================================

def distance(x, y):
    """Distance euclidienne entre deux vecteurs de R^n."""
    return math.sqrt(sum((a - b) ** 2 for a, b in zip(x, y)))


def barycentre(points):
    """Centre de gravité g = somme(p_i * x_i), avec p_i = 1/|N|."""
    p = 1.0 / len(points)
    n = len(points[0])
    return [sum(p * pt[j] for pt in points) for j in range(n)]


def inertie(points, centre):
    """I_x(N) = somme(p_i * d^2(x_i, x)) : dispersion autour du centre."""
    p = 1.0 / len(points)
    return sum(p * distance(pt, centre) ** 2 for pt in points)


def groupage(vecteurs, k, graine=0, max_iter=100):
    """vecteurs : {id_client: [x1, ..., xn]}.
    1) choisir k individus comme centres initiaux
    2) affecter chaque individu au centre le plus proche
    3) recalculer les centres de gravité
    4) s'arrêter quand les groupes sont stables."""
    ids = list(vecteurs.keys())
    initiaux = random.Random(graine).sample(ids, k)
    centres = [list(vecteurs[i]) for i in initiaux]
    ancien = None

    for iteration in range(1, max_iter + 1):
        groupes = [[] for _ in range(k)]
        for i in ids:
            dists = [distance(vecteurs[i], c) for c in centres]
            groupes[dists.index(min(dists))].append(i)   # plus petite distance
        if groupes == ancien:                              # groupes stables
            return groupes, centres, iteration - 1
        ancien = groupes
        for g in range(k):
            if groupes[g]:
                centres[g] = barycentre([vecteurs[i] for i in groupes[g]])
    return groupes, centres, max_iter


def vecteurs_achats(magasin_ventes):
    """Vecteur d'un client = quantité achetée par catégorie."""
    v = {num: [0] * len(CATEGORIES) for num in CLIENTS}
    for f in magasin_ventes:
        v[f["NumCli"]][CATEGORIES.index(f["Categorie"])] += f["Quantite"]
    return v


def vecteurs_visites(magasin_visites):
    """Vecteur d'un client = (nombre de visites, durée totale), normalisé
    entre 0 et 1 pour que la durée (en s) n'écrase pas le nombre de visites."""
    brut = {num: [0, 0] for num in CLIENTS}
    for f in magasin_visites:
        brut[f["NumCli"]][0] += 1
        brut[f["NumCli"]][1] += f["Duree"]
    for j in range(2):
        mini = min(v[j] for v in brut.values())
        maxi = max(v[j] for v in brut.values())
        for v in brut.values():
            v[j] = (v[j] - mini) / (maxi - mini) if maxi > mini else 0.0
    return brut


def rapport_groupage(vecteurs, groupes, centres, noms_colonnes):
    print("Rapport des groupes")
    entete = "Groupe".ljust(9) + "".join(("AVG(%s)" % n).rjust(20) for n in noms_colonnes)
    print(entete + "Nb clients".rjust(12) + "Inertie".rjust(10))
    inertie_totale = 0
    for g, membres in enumerate(groupes):
        if not membres:
            continue
        pts = [vecteurs[i] for i in membres]
        centre = barycentre(pts)
        inr = inertie(pts, centre)
        inertie_totale += inr * len(pts) / len(vecteurs)
        print(("Groupe %d" % (g + 1)).ljust(9)
              + "".join(("%.2f" % c).rjust(20) for c in centre)
              + str(len(membres)).rjust(12) + ("%.2f" % inr).rjust(10))
    print("Inertie intra-groupes (pondérée) : %.3f" % inertie_totale)
    print()
    for g, membres in enumerate(groupes):
        print("  Groupe %d : %s" % (g + 1, ", ".join(CLIENTS[i][0] for i in membres)))
    print()


# ======================================================================
# 5. INTERFACE CONSOLE (cas d'utilisation : Accéder à l'OAD)
# ======================================================================

def demande_entier(texte, defaut):
    rep = input("%s [%s] : " % (texte, defaut)).strip()
    return int(rep) if rep.isdigit() else defaut


def demo_olap(ventes, visites):
    print("=" * 70)
    print("OLAP - magasin VENTES : Catégorie x Trimestre, mesure Quantité")
    afficher_pivot(ventes, "Categorie", "Trimestre", "Quantite")
    print(">> Niveau Trimestre = ROLL-UP du niveau Mois. Ci-dessous : DRILL-DOWN + SLICE (Telephonie)")
    afficher_pivot(coupe(ventes, Categorie="Telephonie"), "Mois", "RegionCli", "PrixTotal")
    print(">> ROTATION : on échange lignes et colonnes")
    afficher_pivot(coupe(ventes, Categorie="Telephonie"), "RegionCli", "Mois", "PrixTotal")
    print("=" * 70)
    print("OLAP - magasin VISITES : Page x Semestre, mesure Durée (s)")
    afficher_pivot(visites, "CategoriePage", "Semestre", "Duree")


def demo_groupage(ventes, visites, k_achats=3, k_visites=2):
    print("=" * 70)
    print("DATA MINING - groupage par catégorie d'achats (k = %d)" % k_achats)
    va = vecteurs_achats(ventes)
    groupes, centres, nb = groupage(va, k_achats)
    print("Convergence après %d itération(s)\n" % nb)
    rapport_groupage(va, groupes, centres, CATEGORIES)
    print("=" * 70)
    print("DATA MINING - groupage par visites (k = %d)" % k_visites)
    vv = vecteurs_visites(visites)
    groupes, centres, nb = groupage(vv, k_visites)
    print("Convergence après %d itération(s)\n" % nb)
    rapport_groupage(vv, groupes, centres, ["NbVisites", "Duree"])


def menu():
    ventes = construire_magasin_ventes()
    visites = construire_magasin_visites()
    while True:
        print("\n===== OAD - Outil d'Aide à la Décision =====")
        print("1. Visualiser un cube (magasin ventes ou visites)")
        print("2. Appliquer une opération OLAP")
        print("3. Appliquer le data mining (groupage)")
        print("4. Quitter")
        choix = input("Votre choix : ").strip()
        if choix == "1":
            print("Axes possibles (ventes) : Categorie, Type, NomCli, VilleCli, RegionCli,"
                  " NomFou, Jour, Mois, Trimestre, Semestre, An")
            l = input("Axe en lignes [Categorie] : ").strip() or "Categorie"
            c = input("Axe en colonnes [Trimestre] : ").strip() or "Trimestre"
            m = input("Mesure (Quantite/PrixTotal) [Quantite] : ").strip() or "Quantite"
            try:
                afficher_pivot(ventes, l, c, m)
            except KeyError as e:
                print("Attribut inconnu :", e)
        elif choix == "2":
            demo_olap(ventes, visites)
        elif choix == "3":
            k = demande_entier("Nombre de groupes k", 3)
            demo_groupage(ventes, visites, k_achats=k)
        elif choix == "4":
            break


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "demo":
        v, vis = construire_magasin_ventes(), construire_magasin_visites()
        demo_olap(v, vis)
        demo_groupage(v, vis)
    else:
        menu()