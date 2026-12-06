# -*- coding: utf-8 -*-
"""
OAD - Outil d'Aide à la Décision pour un site e-commerce
Inspiré de l'article SETIT 2005 (Selmoune, Boukhedouma, Alimazighi).

Python pur (bibliothèque standard uniquement).
Les données viennent des fichiers du site (XML ou CSV) dans le dossier data/,
produits par genere_donnees.py et lus par oad_chargeur.py.

  Module 1 : analyse multidimensionnelle (OLAP) sur 2 magasins (ventes, visites)
  Module 2 : data mining, algorithme de groupage (k-means codé à la main)

Lancement :  python oad.py          (menu interactif)
             python oad.py demo     (démonstration sans saisie)
"""
import csv
import math
import os
import random
import sys

import oad_chargeur as etl
import arbre as arb

import analyse_avancee as av

# ======================================================================
# 1. MODULE OLAP
# ======================================================================

HIERARCHIE_TEMPS = ["Jour", "Mois", "Trimestre", "Semestre", "An"]

MAGASINS = {
    "ventes": {
        "axes": ["Categorie", "Type", "NomCli", "VilleCli", "RegionCli", "NomFou",
                 "Jour", "Mois", "Trimestre", "Semestre", "An"],
        "mesures": ["Quantite", "PrixTotal"],
        "defaut": ("Categorie", "Trimestre", "Quantite"),
    },
    "visites": {
        "axes": ["CategoriePage", "TypePage", "NomCli", "VilleCli", "RegionCli",
                 "Jour", "Mois", "Trimestre", "Semestre", "An"],
        "mesures": ["Duree", "NbVisites"],
        "defaut": ("CategoriePage", "Semestre", "Duree"),
    },
}


def agreger(faits, axes, mesure):
    """Somme de la mesure groupée selon les attributs 'axes'.
    Roll-up = axe plus grossier (Mois -> Trimestre) ; drill-down = axe plus fin."""
    resultat = {}
    for f in faits:
        cle = tuple(f[a] for a in axes)
        resultat[cle] = resultat.get(cle, 0) + f[mesure]
    return resultat


def coupe(faits, **conditions):
    """Slice / dice : ne garde que les faits qui vérifient toutes les conditions."""
    return [f for f in faits if all(f[a] == v for a, v in conditions.items())]


def afficher_pivot(faits, ligne, colonne, mesure, limite=30):
    """Cube en 2D avec totaux. Rotation = échanger 'ligne' et 'colonne'."""
    agg = agreger(faits, [ligne, colonne], mesure)
    if not agg:
        print("(aucune donnée pour cette sélection)\n")
        return
    lignes = sorted({k[0] for k in agg}, key=str)
    colonnes = sorted({k[1] for k in agg}, key=str)
    titre = "%s \\ %s" % (ligne, colonne)
    w0 = max(len(str(x)) for x in lignes + [titre]) + 2
    wc = max(len(str(x)) for x in colonnes + ["Somme", "99999999999"]) + 2

    print("SUM(%s)   lignes=%s   colonnes=%s" % (mesure, ligne, colonne))
    print(titre.ljust(w0) + "".join(str(c).rjust(wc) for c in colonnes) + "Somme".rjust(wc))
    totaux_col = {c: 0 for c in colonnes}
    for i, l in enumerate(lignes):
        total_ligne = 0
        morceaux = []
        for c in colonnes:
            v = agg.get((l, c), 0)
            total_ligne += v
            totaux_col[c] += v
            morceaux.append((str(v) if v else "-").rjust(wc))
        if i < limite:
            print(str(l).ljust(w0) + "".join(morceaux) + str(total_ligne).rjust(wc))
    if len(lignes) > limite:
        print("... (%d lignes de plus, totaux inclus ci-dessous)" % (len(lignes) - limite))
    print("Somme".ljust(w0) + "".join(str(totaux_col[c]).rjust(wc) for c in colonnes)
          + str(sum(totaux_col.values())).rjust(wc))
    print()


def monter(axe):
    """Roll-up : niveau de temps plus grossier (None si impossible)."""
    if axe in HIERARCHIE_TEMPS:
        i = HIERARCHIE_TEMPS.index(axe)
        if i < len(HIERARCHIE_TEMPS) - 1:
            return HIERARCHIE_TEMPS[i + 1]
    return None


def descendre(axe):
    """Drill-down : niveau de temps plus fin (None si impossible)."""
    if axe in HIERARCHIE_TEMPS:
        i = HIERARCHIE_TEMPS.index(axe)
        if i > 0:
            return HIERARCHIE_TEMPS[i - 1]
    return None


# ======================================================================
# 2. MODULE DATA MINING : GROUPAGE (fig. 4.12)
# ======================================================================

def distance(x, y):
    """Distance euclidienne entre deux vecteurs de R^n."""
    return math.sqrt(sum((a - b) ** 2 for a, b in zip(x, y)))


def barycentre(points):
    """Centre de gravité g = somme(p_i * x_i), avec p_i = 1/|N|."""
    p = 1.0 / len(points)
    return [sum(p * pt[j] for pt in points) for j in range(len(points[0]))]


def inertie(points, centre):
    """I_x(N) = somme(p_i * d^2(x_i, x)) : dispersion du nuage autour de x."""
    p = 1.0 / len(points)
    return sum(p * distance(pt, centre) ** 2 for pt in points)


def groupage(vecteurs, k, graine=0, max_iter=100):
    """vecteurs : {NumCli: [x1..xn]}. Suit l'organigramme du papier :
    k centres initiaux -> affectation au centre le plus proche
    -> recalcul des centres -> arrêt quand les groupes sont stables."""
    ids = list(vecteurs.keys())
    initiaux = random.Random(graine).sample(ids, k)
    centres = [list(vecteurs[i]) for i in initiaux]
    ancien = None
    for iteration in range(1, max_iter + 1):
        groupes = [[] for _ in range(k)]
        for i in ids:
            dists = [distance(vecteurs[i], c) for c in centres]
            groupes[dists.index(min(dists))].append(i)
        if groupes == ancien:
            return groupes, iteration - 1
        ancien = groupes
        for g in range(k):
            if groupes[g]:
                centres[g] = barycentre([vecteurs[i] for i in groupes[g]])
    return groupes, max_iter


CATEGORIES = ["Informatique", "Electronique", "Telephonie"]

CRITERES = {
    "achats": ("Groupement par catégorie d'achats", CATEGORIES),
    "visites": ("Groupement par nombre de visites", ["NbVisites"]),
    "duree": ("Groupement par durée de visite (s)", ["DureeTotale"]),
}


def construire_vecteurs(critere, ventes, visites, clients):
    """Un vecteur par client, selon le critère choisi."""
    if critere == "achats":
        v = {n: [0] * len(CATEGORIES) for n in clients}
        for f in ventes:
            v[f["NumCli"]][CATEGORIES.index(f["Categorie"])] += f["Quantite"]
        return v
    if critere == "visites":
        v = {n: [0] for n in clients}
        for f in visites:
            v[f["NumCli"]][0] += 1
        return v
    v = {n: [0] for n in clients}
    for f in visites:
        v[f["NumCli"]][0] += f["Duree"]
    return v


def rapport_groupage(vecteurs, groupes, noms_colonnes, clients):
    print("Rapport des groupes")
    print("Groupe".ljust(9) + "".join(("AVG(%s)" % n).rjust(18) for n in noms_colonnes)
          + "Nb clients".rjust(12) + "Inertie".rjust(12))
    total = 0.0
    for g, membres in enumerate(groupes):
        if not membres:
            print(("Groupe %d" % (g + 1)).ljust(9) + "(vide)")
            continue
        pts = [vecteurs[i] for i in membres]
        centre = barycentre(pts)
        inr = inertie(pts, centre)
        total += inr * len(pts) / len(vecteurs)
        print(("Groupe %d" % (g + 1)).ljust(9)
              + "".join(("%.2f" % c).rjust(18) for c in centre)
              + str(len(membres)).rjust(12) + ("%.2f" % inr).rjust(12))
    print("Inertie intra-groupes pondérée : %.3f (plus petite = groupes plus homogènes)\n" % total)
    for g, membres in enumerate(groupes):
        noms = [clients[i]["NomCli"] for i in membres[:5]]
        suite = " ..." if len(membres) > 5 else ""
        print("  Groupe %d : %s%s" % (g + 1, ", ".join(noms), suite))
    print()


def sauvegarder_groupes(critere, groupes, clients):
    """La « BD groupes » de la fig. 5.1 : un fichier CSV par groupage."""
    chemin = os.path.join(etl.DOSSIER, "groupes_%s.csv" % critere)
    with open(chemin, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["NumCli", "NomCli", "Groupe"])
        for g, membres in enumerate(groupes):
            for i in membres:
                w.writerow([i, clients[i]["NomCli"], g + 1])
    return chemin


def lancer_groupage(critere, k, ventes, visites, clients, graine=0):
    """Validation + calcul + rapport + sauvegarde. Renvoie les groupes."""
    if not 1 <= k <= len(clients):
        print("k doit être compris entre 1 et %d.\n" % len(clients))
        return None
    titre, colonnes = CRITERES[critere]
    print("=" * 72)
    print("%s (k = %d, graine = %d)" % (titre, k, graine))
    vecteurs = construire_vecteurs(critere, ventes, visites, clients)
    groupes, nb = groupage(vecteurs, k, graine)
    print("Convergence après %d itération(s)\n" % nb)
    rapport_groupage(vecteurs, groupes, colonnes, clients)
    print("Groupes sauvegardés dans %s\n" % sauvegarder_groupes(critere, groupes, clients))
    return groupes


# ======================================================================
# 3. INTERFACE CONSOLE
# ======================================================================

def choisir(texte, options, defaut=None):
    """Affiche une liste numérotée ; renvoie l'option choisie (numéro ou nom)."""
    print(texte)
    for i, o in enumerate(options, 1):
        marque = "  (défaut)" if o == defaut else ""
        print("  %d. %s%s" % (i, o, marque))
    while True:
        rep = input("Choix : ").strip()
        if not rep and defaut is not None:
            return defaut
        if rep.isdigit() and 1 <= int(rep) <= len(options):
            return options[int(rep) - 1]
        if rep in options:
            return rep
        print("Choix invalide, réessayez.")


def demander_entier(texte, defaut):
    rep = input("%s [%s] : " % (texte, defaut)).strip()
    if not rep:
        return defaut
    if not rep.lstrip("-").isdigit():
        print("Ce n'est pas un nombre, valeur par défaut utilisée (%s)." % defaut)
        return defaut
    return int(rep)


def menu_olap(magasins):
    nom = choisir("\nQuel magasin de données ?", list(MAGASINS), "ventes")
    faits_base = magasins[nom]
    cfg = MAGASINS[nom]
    ligne, colonne, mesure = cfg["defaut"]
    filtres = {}

    while True:
        faits = coupe(faits_base, **filtres) if filtres else faits_base
        print("\n--- OLAP sur le magasin %s ---" % nom)
        print("lignes=%s  colonnes=%s  mesure=%s  filtres=%s  (%d faits)"
              % (ligne, colonne, mesure, filtres or "aucun", len(faits)))
        print("1. Afficher le cube        2. Pliage (roll-up)      3. Dépliage (drill-down)")
        print("4. Rotation                5. Coupe (slice/dice)    6. Retirer les coupes")
        print("7. Changer axes / mesure   0. Retour")
        c = input("Votre choix : ").strip()
        if c == "1":
            print()
            afficher_pivot(faits, ligne, colonne, mesure)
        elif c in ("2", "3"):
            fonction = monter if c == "2" else descendre
            if fonction(colonne):
                colonne = fonction(colonne)
            elif fonction(ligne):
                ligne = fonction(ligne)
            else:
                print("Aucun axe temporel à plier/déplier : mets un niveau de temps "
                      "(Jour, Mois, Trimestre, Semestre, An) en ligne ou en colonne (option 7).")
                continue
            print()
            afficher_pivot(faits, ligne, colonne, mesure)
        elif c == "4":
            ligne, colonne = colonne, ligne
            print()
            afficher_pivot(faits, ligne, colonne, mesure)
        elif c == "5":
            attribut = choisir("Attribut à filtrer :", cfg["axes"])
            valeurs = sorted({str(f[attribut]) for f in faits_base})
            if len(valeurs) > 40:
                valeur = input("Valeur exacte de %s : " % attribut).strip()
            else:
                valeur = choisir("Valeur de %s :" % attribut, valeurs)
            if valeur not in valeurs:
                print("Valeur inconnue pour %s.\n" % attribut)
                continue
            filtres[attribut] = valeur
            print()
            afficher_pivot(coupe(faits_base, **filtres), ligne, colonne, mesure)
        elif c == "6":
            filtres = {}
            print("Coupes retirées.")
        elif c == "7":
            ligne = choisir("Axe en lignes :", cfg["axes"], ligne)
            colonne = choisir("Axe en colonnes :", cfg["axes"], colonne)
            mesure = choisir("Mesure :", cfg["mesures"], mesure)
        elif c == "0":
            return
        else:
            print("Choix invalide.")


def menu_groupage(ventes, visites, clients):
    cle = choisir("\nCritère de groupage ?", list(CRITERES), "achats")
    k = demander_entier("Nombre de groupes k", 3)
    graine = demander_entier("Graine aléatoire (change le tirage des centres initiaux)", 0)
    lancer_groupage(cle, k, ventes, visites, clients, graine)


def menu_arbre(ventes, visites, sessions):
    """Arbre de décision : construit, affiche, puis permet de tester une session."""
    arbre = arb.lancer_arbre(visites, ventes, sessions)
    while True:
        print("1. Tester une session à la main")
        print("2. Retour")
        c = input("Votre choix : ").strip()
        if c == "1":
            arb.tester_session(arbre)
        elif c == "2":
            return
        else:
            print("Choix invalide.")


def menu_principal(ventes, visites, clients, format_, sessions):
    magasins = {"ventes": ventes, "visites": visites}
    while True:
        print("\n===== OAD - Outil d'Aide à la Décision (données : %s) =====" % format_.upper())
        print("1. Analyse multidimensionnelle (OLAP)")
        print("2. Data mining : groupage des clients")
        print("3. Data mining : arbre de décision (prédire un achat)")
        print("4. Analyses avancées (normalisation, coude, RFM, règles d'association)")
        print("5. Quitter")
        c = input("Votre choix : ").strip()
        if c == "1":
            menu_olap(magasins)
        elif c == "2":
            menu_groupage(ventes, visites, clients)
        elif c == "3":
            menu_arbre(ventes, visites, sessions)
        elif c == "4":
            av.menu_avance(ventes, visites, clients)
        elif c == "5":
            return
        else:
            print("Choix invalide.")


def demonstration(ventes, visites, clients, sessions):
    print("#" * 72)
    print("OLAP - ventes : Catégorie x Trimestre, mesure Quantité")
    afficher_pivot(ventes, "Categorie", "Trimestre", "Quantite")
    print(">> DRILL-DOWN : Trimestre -> Mois, avec COUPE sur Telephonie")
    afficher_pivot(coupe(ventes, Categorie="Telephonie"), "Mois", "RegionCli", "PrixTotal")
    print(">> ROTATION : lignes et colonnes échangées")
    afficher_pivot(coupe(ventes, Categorie="Telephonie"), "RegionCli", "Mois", "PrixTotal")
    print(">> ROLL-UP : Trimestre -> Semestre")
    afficher_pivot(ventes, "Categorie", "Semestre", "PrixTotal")
    print("OLAP - visites : type de page x semestre, mesure Durée (s)")
    afficher_pivot(visites, "CategoriePage", "Semestre", "Duree")
    for critere in ("achats", "visites", "duree"):
        lancer_groupage(critere, 3, ventes, visites, clients)
    arb.lancer_arbre(visites, ventes, sessions)
    av.demonstration(ventes, visites, clients)


def main():
    format_ = "xml"
    args = [a for a in sys.argv[1:]]
    if "csv" in args:
        format_ = "csv"
    try:
        ventes, visites, dim, sessions = etl.charger_entrepot(format_)
    except FileNotFoundError as e:
        print("Erreur :", e)
        return
    clients = dim["clients"]
    print("Entrepôt chargé : %d ventes, %d visites, %d clients."
          % (len(ventes), len(visites), len(clients)))
    if "demo" in args:
        demonstration(ventes, visites, clients, sessions)
    else:
        menu_principal(ventes, visites, clients, format_, sessions)


if __name__ == "__main__":
    main()