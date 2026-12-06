# -*- coding: utf-8 -*-
"""
Analyses avancées de l'OAD (extensions du module data mining du papier SETIT 2005).
Python pur, bibliothèque standard uniquement.

  1. Normalisation (z-score) : indispensable dès qu'on combine des variables
     d'unités différentes (secondes, nombre d'achats, dinars...).
  2. Choix de k : méthode du coude + indice de silhouette, avec plusieurs
     lancements de l'algorithme (le papier tire les centres au hasard).
  3. Segmentation RFM : Récence, Fréquence, Montant (standard du CRM).
  4. Règles d'association (algorithme Apriori) : « qui achète A achète aussi B ».
     C'est l'objectif n°2 du data mining du papier (section 2.4).

Lancement :  python analyse_avancee.py         (démonstration complète)
             python analyse_avancee.py menu    (menu interactif)
"""
import csv
import math
import os
import random
import sys
from datetime import date, timedelta
from itertools import combinations

import oad_chargeur as etl


# ======================================================================
# Outils de base (mêmes définitions que le papier, section 4.5)
# ======================================================================

def distance(x, y):
    return math.sqrt(sum((a - b) ** 2 for a, b in zip(x, y)))


def barycentre(points):
    n = len(points)
    return [sum(pt[j] for pt in points) / n for j in range(len(points[0]))]


def kmeans(vecteurs, k, graine=0, max_iter=100):
    """Algorithme de groupage de la fig. 4.12. vecteurs : {NumCli: [x1..xn]}."""
    ids = list(vecteurs)
    centres = [list(vecteurs[i]) for i in random.Random(graine).sample(ids, k)]
    ancien = None
    for iteration in range(1, max_iter + 1):
        groupes = [[] for _ in range(k)]
        for i in ids:
            d = [distance(vecteurs[i], c) for c in centres]
            groupes[d.index(min(d))].append(i)
        if groupes == ancien:
            break
        ancien = groupes
        for g in range(k):
            if groupes[g]:
                centres[g] = barycentre([vecteurs[i] for i in groupes[g]])
    return groupes


def inertie_intra(vecteurs, groupes):
    """Somme des inerties des groupes autour de leur barycentre, avec poids 1/N."""
    n = len(vecteurs)
    total = 0.0
    for g in groupes:
        if g:
            c = barycentre([vecteurs[i] for i in g])
            total += sum(distance(vecteurs[i], c) ** 2 for i in g) / n
    return total


def kmeans_multi(vecteurs, k, essais=10):
    """Relance l'algorithme avec des graines différentes et garde le meilleur
    résultat (inertie intra-groupes minimale) : corrige l'instabilité du tirage."""
    meilleur, meilleure_inertie = None, None
    for graine in range(essais):
        g = kmeans(vecteurs, k, graine)
        inr = inertie_intra(vecteurs, g)
        if meilleure_inertie is None or inr < meilleure_inertie:
            meilleur, meilleure_inertie = g, inr
    return meilleur, meilleure_inertie


# ======================================================================
# 1. NORMALISATION
# ======================================================================

def normaliser(vecteurs):
    """z = (x - moyenne) / écart-type, colonne par colonne.
    Chaque variable a alors moyenne 0 et écart-type 1 : plus aucune ne domine."""
    ids = list(vecteurs)
    n, dim = len(ids), len(vecteurs[ids[0]])
    moy = [sum(vecteurs[i][j] for i in ids) / n for j in range(dim)]
    ecart = []
    for j in range(dim):
        var = sum((vecteurs[i][j] - moy[j]) ** 2 for i in ids) / n
        ecart.append(math.sqrt(var) or 1.0)       # colonne constante : on évite /0
    norm = {i: [(vecteurs[i][j] - moy[j]) / ecart[j] for j in range(dim)] for i in ids}
    return norm, moy, ecart


VARIABLES_PROFIL = ["NbSessions", "DureeTotale", "NbAchats", "CA"]


def vecteurs_profil(ventes, visites, clients):
    """Un vecteur par client : sessions, durée totale (s), sessions avec achat, CA (DA)."""
    sessions = {n: set() for n in clients}
    duree = {n: 0 for n in clients}
    achats = {n: set() for n in clients}
    ca = {n: 0 for n in clients}
    for v in visites:
        sessions[v["NumCli"]].add(v["NumVisite"])
        duree[v["NumCli"]] += v["Duree"]
    for v in ventes:
        achats[v["NumCli"]].add(v["NumVisite"])
        ca[v["NumCli"]] += v["PrixTotal"]
    return {n: [len(sessions[n]), duree[n], len(achats[n]), ca[n]] for n in clients}


def comparer_normalisation(vecteurs, k=3):
    print("=" * 72)
    print("1. NORMALISATION : profil client = %s, k = %d" % (", ".join(VARIABLES_PROFIL), k))
    norm, moy, ecart = normaliser(vecteurs)
    print("\nÉchelle des variables (avant normalisation) :")
    print("  %-12s %14s %14s" % ("variable", "moyenne", "écart-type"))
    for j, nom in enumerate(VARIABLES_PROFIL):
        print("  %-12s %14.1f %14.1f" % (nom, moy[j], ecart[j]))

    for titre, vec in (("SANS normalisation", vecteurs), ("AVEC normalisation", norm)):
        groupes, _ = kmeans_multi(vec, k)
        print("\n%s :" % titre)
        print("  %-8s %10s %s" % ("Groupe", "Nb clients",
                                  "   moyenne de chaque variable (échelle d'origine)"))
        for g, membres in enumerate(sorted(groupes, key=len, reverse=True), 1):
            c = barycentre([vecteurs[i] for i in membres])
            print("  %-8d %10d    %s" % (g, len(membres),
                  "  ".join("%s=%.0f" % (VARIABLES_PROFIL[j][:6], c[j]) for j in range(len(c)))))
    print("\nÀ retenir : sans normalisation, le CA (en dizaines de milliers de DA) et la")
    print("durée (en secondes) écrasent les autres variables : la distance ne mesure")
    print("presque plus que le CA. Avec le z-score, les 4 variables pèsent pareil.\n")


# ======================================================================
# 2. CHOIX DE k : COUDE + SILHOUETTE
# ======================================================================

def silhouette(vecteurs, groupes):
    """s(i) = (b - a) / max(a, b) ; a = distance moyenne au sein de son groupe,
    b = distance moyenne au groupe voisin le plus proche. Proche de 1 = bien classé."""
    groupes = [g for g in groupes if g]
    total, nb = 0.0, 0
    for gi, g in enumerate(groupes):
        for i in g:
            if len(g) == 1:
                nb += 1
                continue                      # s = 0 pour un groupe d'un seul point
            a = sum(distance(vecteurs[i], vecteurs[j]) for j in g if j != i) / (len(g) - 1)
            b = min(sum(distance(vecteurs[i], vecteurs[j]) for j in h) / len(h)
                    for hi, h in enumerate(groupes) if hi != gi)
            total += (b - a) / max(a, b) if max(a, b) > 0 else 0.0
            nb += 1
    return total / nb


def courbe_coude(vecteurs, kmax=8, essais=10):
    """Renvoie [(k, inertie, silhouette)] pour k = 1..kmax (meilleur de 'essais' lancements)."""
    resultat = []
    for k in range(1, kmax + 1):
        groupes, inr = kmeans_multi(vecteurs, k, essais)
        resultat.append((k, inr, silhouette(vecteurs, groupes) if k > 1 else None))
    return resultat


def choisir_k(courbe):
    """k de silhouette maximale (k >= 2)."""
    return max((c for c in courbe if c[2] is not None), key=lambda c: c[2])[0]


def afficher_coude(courbe):
    maxi = courbe[0][1]
    print("   k   inertie    silhouette")
    for k, inr, sil in courbe:
        barre = "#" * int(40 * inr / maxi)
        print("  %2d  %8.3f   %s   %s" % (k, inr, "   -  " if sil is None else "%6.3f" % sil, barre))
    k = choisir_k(courbe)
    print("\n  -> Le coude : là où l'inertie cesse de chuter vite (la barre se stabilise).")
    print("  -> Silhouette maximale pour k = %d : c'est le k conseillé.\n" % k)


def etude_k(vecteurs_norm, kmax=8):
    print("=" * 72)
    print("2. CHOIX DU NOMBRE DE GROUPES k (données normalisées, 10 lancements par k)\n")
    courbe = courbe_coude(vecteurs_norm, kmax)
    afficher_coude(courbe)
    return choisir_k(courbe)


# ======================================================================
# 3. SEGMENTATION RFM
# ======================================================================

def score_quintile(valeur, toutes):
    """Note de 1 à 5 selon le rang de la valeur parmi toutes (5 = meilleur)."""
    moins = sum(1 for v in toutes if v < valeur)
    return min(5, 1 + int(5 * moins / len(toutes)))


def segment(r, f, m):
    if r >= 4 and f >= 4:
        return "Champions"
    if f >= 4:
        return "Fidèles"
    if r >= 4 and f <= 2:
        return "Récents (à fidéliser)"
    if r <= 2 and f >= 3:
        return "À risque"
    if r <= 2 and f <= 2:
        return "Endormis / perdus"
    return "Occasionnels"


def calcul_rfm(ventes, clients):
    """Récence = jours depuis le dernier achat ; Fréquence = nombre de sessions avec achat ;
    Montant = total dépensé (DA). Les clients sans achat sont classés à part."""
    dernier = {}
    freq = {}
    montant = {}
    for v in ventes:
        n = v["NumCli"]
        dernier[n] = max(dernier.get(n, ""), v["Jour"])
        freq.setdefault(n, set()).add(v["NumVisite"])
        montant[n] = montant.get(n, 0) + v["PrixTotal"]
    ref = date.fromisoformat(max(dernier.values())) + timedelta(days=1)
    rec = {n: (ref - date.fromisoformat(j)).days for n, j in dernier.items()}
    fre = {n: len(s) for n, s in freq.items()}

    r_vals, f_vals, m_vals = list(rec.values()), list(fre.values()), list(montant.values())
    lignes = []
    for n in clients:
        if n not in rec:
            lignes.append({"NumCli": n, "NomCli": clients[n]["NomCli"], "Recence": "",
                           "Frequence": 0, "Montant": 0, "R": 0, "F": 0, "M": 0,
                           "Segment": "Sans achat"})
            continue
        r = 6 - score_quintile(rec[n], r_vals)         # récence faible = bon score
        f = score_quintile(fre[n], f_vals)
        m = score_quintile(montant[n], m_vals)
        lignes.append({"NumCli": n, "NomCli": clients[n]["NomCli"], "Recence": rec[n],
                       "Frequence": fre[n], "Montant": montant[n], "R": r, "F": f, "M": m,
                       "Segment": segment(r, f, m)})
    return lignes, ref


def rapport_rfm(lignes, ref):
    print("=" * 72)
    print("3. SEGMENTATION RFM (date de référence : %s)\n" % ref)
    segs = {}
    for l in lignes:
        segs.setdefault(l["Segment"], []).append(l)
    print("  %-24s %6s %12s %12s %14s %12s" %
          ("Segment", "Clients", "Récence moy.", "Fréq. moy.", "Montant moy.", "CA total"))
    for nom, ls in sorted(segs.items(), key=lambda x: -sum(l["Montant"] for l in x[1])):
        achetes = [l for l in ls if l["Recence"] != ""]
        if achetes:
            rm = sum(l["Recence"] for l in achetes) / len(achetes)
            fm = sum(l["Frequence"] for l in achetes) / len(achetes)
            mm = sum(l["Montant"] for l in achetes) / len(achetes)
        else:
            rm = fm = mm = 0
        print("  %-24s %6d %9.0f j %12.1f %11.0f DA %9d DA" %
              (nom, len(ls), rm, fm, mm, sum(l["Montant"] for l in ls)))
    total = sum(l["Montant"] for l in lignes)
    champs = sum(l["Montant"] for l in segs.get("Champions", []))
    if total and champs:
        print("\n  Les Champions (%d clients sur %d) font %.0f %% du CA."
              % (len(segs["Champions"]), len(lignes), 100.0 * champs / total))
    print("\n  Actions possibles : récompenser les Champions, relancer les clients À risque,")
    print("  fidéliser les Récents, offre de réactivation pour les Endormis.\n")


def sauvegarder_rfm(lignes):
    chemin = os.path.join(etl.DOSSIER, "rfm.csv")
    champs = ["NumCli", "NomCli", "Recence", "Frequence", "Montant", "R", "F", "M", "Segment"]
    with open(chemin, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=champs)
        w.writeheader()
        w.writerows(lignes)
    return chemin


# ======================================================================
# 4. RÈGLES D'ASSOCIATION (Apriori)
# ======================================================================

def paniers(ventes, niveau="session"):
    """Un panier = ensemble des produits achetés pendant une session (ou par un client)."""
    cle = "NumVisite" if niveau == "session" else "NumCli"
    p = {}
    for v in ventes:
        p.setdefault(v[cle], set()).add(v["Type"])
    return [frozenset(s) for s in p.values()]


def apriori(liste_paniers, min_support, max_taille=2):
    """Renvoie {itemset: support}. Principe : un ensemble ne peut être fréquent que si
    tous ses sous-ensembles le sont, donc on construit niveau par niveau."""
    n = len(liste_paniers)
    seuil = min_support * n
    comptes = {}
    for p in liste_paniers:
        for item in p:
            comptes[frozenset([item])] = comptes.get(frozenset([item]), 0) + 1
    courant = {s: c for s, c in comptes.items() if c >= seuil}
    frequents = dict(courant)
    taille = 2
    while courant and taille <= max_taille:
        precedent = list(courant)
        candidats = set()
        for a, b in combinations(precedent, 2):
            u = a | b
            if len(u) == taille and all(frozenset(s) in courant for s in combinations(u, taille - 1)):
                candidats.add(u)
        comptes = {c: 0 for c in candidats}
        for p in liste_paniers:
            for c in candidats:
                if c <= p:
                    comptes[c] += 1
        courant = {s: c for s, c in comptes.items() if c >= seuil}
        frequents.update(courant)
        taille += 1
    return {s: c / n for s, c in frequents.items()}


def regles_association(frequents, min_conf):
    """Pour chaque ensemble fréquent, toutes les règles A -> B.
    support = P(A et B) ; confiance = P(B | A) ; lift = confiance / P(B)."""
    regles = []
    for ens, supp in frequents.items():
        if len(ens) < 2:
            continue
        for taille in range(1, len(ens)):
            for a in combinations(sorted(ens), taille):
                a = frozenset(a)
                b = ens - a
                conf = supp / frequents[a]
                if conf >= min_conf:
                    regles.append({"si": sorted(a), "alors": sorted(b), "support": supp,
                                   "confiance": conf, "lift": conf / frequents[b]})
    regles.sort(key=lambda r: (-r["lift"], -r["confiance"]))
    return regles


def rapport_regles(ventes, niveau, min_support, min_conf, top=8, max_taille=2):
    lp = paniers(ventes, niveau)
    freq = apriori(lp, min_support, max_taille)
    regles = regles_association(freq, min_conf)
    nb = len([1 for r in lp if len(r) >= 2])
    print("  Paniers (%s) : %d, dont %d avec au moins 2 produits | support >= %.0f %%, confiance >= %.0f %%"
          % (niveau, len(lp), nb, 100 * min_support, 100 * min_conf))
    if not regles:
        print("  Aucune règle ne passe ces seuils.\n")
        return regles
    print("  %-34s %8s %10s %7s" % ("Règle", "support", "confiance", "lift"))
    for r in regles[:top]:
        print("  %-34s %7.1f%% %9.0f%% %7.2f" % (
            "%s -> %s" % (" + ".join(r["si"]), " + ".join(r["alors"])),
            100 * r["support"], 100 * r["confiance"], r["lift"]))
    print()
    return regles


def sauvegarder_regles(regles, nom="regles_association.csv"):
    chemin = os.path.join(etl.DOSSIER, nom)
    with open(chemin, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Si", "Alors", "Support", "Confiance", "Lift"])
        for r in regles:
            w.writerow([" + ".join(r["si"]), " + ".join(r["alors"]),
                        "%.4f" % r["support"], "%.4f" % r["confiance"], "%.3f" % r["lift"]])
    return chemin


def demo_regles(ventes):
    print("=" * 72)
    print("4. RÈGLES D'ASSOCIATION (Apriori)\n")
    print("  a) Panier = une session d'achat")
    rapport_regles(ventes, "session", 0.01, 0.15)
    print("  b) Panier = tout ce qu'un client a acheté sur l'année")
    regles = rapport_regles(ventes, "client", 0.10, 0.50)
    print("  Lecture : lift > 1 = les deux produits sont achetés ensemble plus souvent que")
    print("  par hasard ; lift = 1 = indépendants ; lift < 1 = ils s'excluent.")
    if regles:
        print("  Règles sauvegardées dans %s\n" % sauvegarder_regles(regles))


# ======================================================================
# Menu et démonstration
# ======================================================================

def demander(texte, defaut, mini, maxi):
    rep = input("%s [%s] : " % (texte, defaut)).strip()
    if not rep:
        return defaut
    if rep.replace(".", "", 1).isdigit() and mini <= float(rep) <= maxi:
        return float(rep) if "." in rep else int(rep)
    print("Valeur refusée (attendu entre %s et %s), défaut utilisé." % (mini, maxi))
    return defaut


def menu_avance(ventes, visites, clients):
    vec = vecteurs_profil(ventes, visites, clients)
    norm, _, _ = normaliser(vec)
    while True:
        print("\n--- Analyses avancées ---")
        print("1. Normalisation : groupage avec / sans z-score")
        print("2. Choix du nombre de groupes (coude + silhouette)")
        print("3. Segmentation RFM")
        print("4. Règles d'association (Apriori)")
        print("0. Retour")
        c = input("Votre choix : ").strip()
        if c == "1":
            k = demander("Nombre de groupes k", 3, 1, len(clients))
            comparer_normalisation(vec, k)
        elif c == "2":
            etude_k(norm, demander("k maximal à tester", 8, 2, 15))
        elif c == "3":
            lignes, ref = calcul_rfm(ventes, clients)
            rapport_rfm(lignes, ref)
            print("Résultat sauvegardé dans %s\n" % sauvegarder_rfm(lignes))
        elif c == "4":
            niveau = "session" if input("Panier : 1=session, 2=client [1] : ").strip() != "2" else "client"
            s = demander("Support minimal (0.01 = 1 %)", 0.01 if niveau == "session" else 0.10, 0.001, 1.0)
            conf = demander("Confiance minimale (0.5 = 50 %)", 0.15 if niveau == "session" else 0.5, 0.01, 1.0)
            regles = rapport_regles(ventes, niveau, float(s), float(conf), top=15)
            if regles:
                print("Règles sauvegardées dans %s\n" % sauvegarder_regles(regles))
        elif c == "0":
            return
        else:
            print("Choix invalide.")


def demonstration(ventes, visites, clients):
    vec = vecteurs_profil(ventes, visites, clients)
    comparer_normalisation(vec, 3)
    norm, _, _ = normaliser(vec)
    etude_k(norm)
    lignes, ref = calcul_rfm(ventes, clients)
    rapport_rfm(lignes, ref)
    print("RFM sauvegardé dans %s\n" % sauvegarder_rfm(lignes))
    demo_regles(ventes)


if __name__ == "__main__":
    fmt = "csv" if "csv" in sys.argv else "xml"
    ven, vis, dim, _ = etl.charger_entrepot(fmt)
    if "menu" in sys.argv:
        menu_avance(ven, vis, dim["clients"])
    else:
        demonstration(ven, vis, dim["clients"])