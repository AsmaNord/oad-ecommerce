# -*- coding: utf-8 -*-
"""
Arbre de décision pour l'OAD : la session de navigation finit-elle par un achat ?

Prolonge le module de data mining du papier (SETIT 2005) : le groupage segmente
les clients, l'arbre ajoute la PRÉDICTION (objectif 1 du data mining, section 2.4).
La conclusion du papier propose d'ailleurs d'enrichir le module avec d'autres
techniques de classification.

Tout est codé à la main (Python pur) :
  - entropie de Shannon
  - gain d'information
  - construction récursive (ID3 pour les attributs catégoriels,
    seuil binaire pour les attributs numériques, comme C4.5)
  - règles lisibles, prédiction, évaluation sur un jeu de test
"""
import json
import math
import os
import random
from collections import Counter

ATTR_CAT = ["Appareil", "Source", "Region", "Panier", "CategorieVue"]
ATTR_NUM = ["NbPages", "DureeTotale"]
CIBLE = "Achat"          # valeurs : "Oui" / "Non"


# ======================================================================
# 1. JEU DE DONNÉES : une ligne par session
# ======================================================================

def construire_jeu(visites, ventes, sessions):
    """Une ligne par session : attributs d'entrée + cible Achat (Oui/Non).
    - Panier       : la session est passée par la page Panier
    - NbPages      : nombre de pages vues
    - DureeTotale  : durée totale de la session (s)
    - CategorieVue : catégorie du catalogue la plus consultée
    - Achat        : la session apparaît dans la table des ventes
    """
    infos = {}
    for v in visites:
        s = infos.setdefault(v["NumVisite"], {"nb": 0, "duree": 0, "panier": False,
                                              "cats": Counter(), "region": v["RegionCli"]})
        s["nb"] += 1
        s["duree"] += v["Duree"]
        if v["TypePage"] == "Panier":
            s["panier"] = True
        if v["TypePage"] == "Catalogue":
            s["cats"][v["CategoriePage"]] += 1
    achetes = {v["NumVisite"] for v in ventes}

    jeu = []
    for ses in sessions:
        i = infos.get(ses["NumVisite"])
        if i is None:
            continue
        jeu.append({
            "Appareil": ses["Appareil"], "Source": ses["Source"], "Region": i["region"],
            "Panier": "Oui" if i["panier"] else "Non",
            "CategorieVue": i["cats"].most_common(1)[0][0] if i["cats"] else "Aucune",
            "NbPages": i["nb"], "DureeTotale": i["duree"],
            CIBLE: "Oui" if ses["NumVisite"] in achetes else "Non",
        })
    return jeu


def separer(jeu, part_test=0.3, graine=1):
    """Apprentissage / test : on construit l'arbre sur l'un, on le juge sur l'autre."""
    lignes = jeu[:]
    random.Random(graine).shuffle(lignes)
    n_test = int(len(lignes) * part_test)
    return lignes[n_test:], lignes[:n_test]


# ======================================================================
# 2. ENTROPIE ET GAIN D'INFORMATION
# ======================================================================

def compter(lignes):
    return Counter(l[CIBLE] for l in lignes)


def entropie(effectifs):
    """H(S) = - somme p_i * log2(p_i).  0 = groupe pur ; 1 = mélange 50/50 (2 classes)."""
    total = sum(effectifs.values())
    if total == 0:
        return 0.0
    h = 0.0
    for n in effectifs.values():
        if n:
            p = n / total
            h -= p * math.log2(p)
    return h


def gain_information(lignes, parties):
    """Gain(S, A) = H(S) - somme (|S_v| / |S|) * H(S_v)."""
    n = len(lignes)
    apres = sum(len(p) / n * entropie(compter(p)) for p in parties if p)
    return entropie(compter(lignes)) - apres


def seuils_candidats(valeurs, maxi=40):
    """Points milieux entre valeurs distinctes consécutives (limités à 'maxi')."""
    v = sorted(set(valeurs))
    milieux = [(v[i] + v[i + 1]) / 2.0 for i in range(len(v) - 1)]
    if len(milieux) > maxi:
        pas = len(milieux) / float(maxi)
        milieux = [milieux[int(i * pas)] for i in range(maxi)]
    return milieux


def gain_par_attribut(lignes, attributs_cat):
    """{attribut: (gain, seuil)} ; seuil = None pour un attribut catégoriel."""
    resultat = {}
    for a in attributs_cat:
        groupes = {}
        for l in lignes:
            groupes.setdefault(l[a], []).append(l)
        resultat[a] = (gain_information(lignes, list(groupes.values())), None)
    for a in ATTR_NUM:
        meilleur = (0.0, None)
        for s in seuils_candidats([l[a] for l in lignes]):
            gauche = [l for l in lignes if l[a] <= s]
            droite = [l for l in lignes if l[a] > s]
            g = gain_information(lignes, [gauche, droite])
            if g > meilleur[0]:
                meilleur = (g, s)
        resultat[a] = meilleur
    return resultat


# ======================================================================
# 3. CONSTRUCTION RÉCURSIVE
# ======================================================================

def construire(lignes, attributs_cat, profondeur=0, max_prof=3, min_ech=30, min_gain=0.001):
    """Choisit l'attribut de plus grand gain, découpe, recommence sur chaque morceau.
    Arrêt : groupe pur, trop petit, profondeur max, ou gain insignifiant."""
    eff = compter(lignes)
    classe = eff.most_common(1)[0][0]
    feuille = {"feuille": True, "classe": classe, "effectifs": dict(eff)}
    if profondeur >= max_prof or len(lignes) < min_ech or len(eff) == 1:
        return feuille

    gains = gain_par_attribut(lignes, attributs_cat)
    a = max(gains, key=lambda x: gains[x][0])
    gain, seuil = gains[a]
    if gain < min_gain:
        return feuille

    noeud = {"feuille": False, "attribut": a, "gain": gain, "n": len(lignes),
             "classe": classe, "effectifs": dict(eff)}
    if a in ATTR_CAT:
        groupes = {}
        for l in lignes:
            groupes.setdefault(l[a], []).append(l)
        reste = [c for c in attributs_cat if c != a]   # ID3 : un attribut catégoriel ne sert qu'une fois
        noeud["type"] = "cat"
        noeud["enfants"] = {v: construire(g, reste, profondeur + 1, max_prof, min_ech, min_gain)
                            for v, g in groupes.items()}
    else:
        noeud["type"] = "num"
        noeud["seuil"] = seuil
        noeud["gauche"] = construire([l for l in lignes if l[a] <= seuil], attributs_cat,
                                     profondeur + 1, max_prof, min_ech, min_gain)
        noeud["droite"] = construire([l for l in lignes if l[a] > seuil], attributs_cat,
                                     profondeur + 1, max_prof, min_ech, min_gain)
    return noeud


# ======================================================================
# 4. PRÉDICTION, RÈGLES, ÉVALUATION
# ======================================================================

def predire(noeud, ligne):
    """Descend dans l'arbre ; renvoie (classe prédite, proportion d'achats dans la feuille)."""
    while not noeud["feuille"]:
        a = noeud["attribut"]
        if noeud["type"] == "cat":
            suivant = noeud["enfants"].get(ligne[a])
            if suivant is None:              # valeur jamais vue à l'apprentissage
                break
            noeud = suivant
        else:
            noeud = noeud["gauche"] if ligne[a] <= noeud["seuil"] else noeud["droite"]
    eff = noeud["effectifs"]
    return noeud["classe"], eff.get("Oui", 0) / float(sum(eff.values()))


def description_feuille(noeud):
    eff = noeud["effectifs"]
    n = sum(eff.values())
    return "-> Achat = %s   (%d sessions, %.0f %% d'achats)" % (
        noeud["classe"], n, 100.0 * eff.get("Oui", 0) / n)


def afficher_arbre(noeud, indent=""):
    if noeud["feuille"]:
        print(indent + description_feuille(noeud))
        return
    a = noeud["attribut"]
    if noeud["type"] == "cat":
        for v in sorted(noeud["enfants"]):
            print("%s%s = %s" % (indent, a, v))
            afficher_arbre(noeud["enfants"][v], indent + "    ")
    else:
        print("%s%s <= %g" % (indent, a, noeud["seuil"]))
        afficher_arbre(noeud["gauche"], indent + "    ")
        print("%s%s > %g" % (indent, a, noeud["seuil"]))
        afficher_arbre(noeud["droite"], indent + "    ")


def regles(noeud, conditions=()):
    """Liste de (conditions, feuille) : une règle SI ... ALORS par feuille."""
    if noeud["feuille"]:
        return [(list(conditions), noeud)]
    a = noeud["attribut"]
    sortie = []
    if noeud["type"] == "cat":
        for v in sorted(noeud["enfants"]):
            sortie += regles(noeud["enfants"][v], conditions + ("%s = %s" % (a, v),))
    else:
        sortie += regles(noeud["gauche"], conditions + ("%s <= %g" % (a, noeud["seuil"]),))
        sortie += regles(noeud["droite"], conditions + ("%s > %g" % (a, noeud["seuil"]),))
    return sortie


def afficher_regles(arbre):
    toutes = regles(arbre)
    toutes.sort(key=lambda r: -r[1]["effectifs"].get("Oui", 0) / float(sum(r[1]["effectifs"].values())))
    for i, (conds, feuille) in enumerate(toutes, 1):
        eff = feuille["effectifs"]
        n = sum(eff.values())
        print("R%d. SI %s" % (i, "\n      ET ".join(conds) if conds else "(toujours)"))
        print("     ALORS Achat = %s   (%d sessions, %.0f %% d'achats)\n"
              % (feuille["classe"], n, 100.0 * eff.get("Oui", 0) / n))


def evaluer(arbre, lignes):
    """Matrice de confusion et mesures, la classe d'intérêt étant « Oui »."""
    vp = fp = fn = vn = 0
    for l in lignes:
        prevu, _ = predire(arbre, l)
        reel = l[CIBLE]
        if prevu == "Oui" and reel == "Oui":
            vp += 1
        elif prevu == "Oui":
            fp += 1
        elif reel == "Oui":
            fn += 1
        else:
            vn += 1
    n = len(lignes)
    return {"vp": vp, "fp": fp, "fn": fn, "vn": vn,
            "exactitude": (vp + vn) / float(n),
            "precision": vp / float(vp + fp) if vp + fp else 0.0,
            "rappel": vp / float(vp + fn) if vp + fn else 0.0}


def importance(noeud, acc=None):
    """Somme (gain x effectif) des découpages de chaque attribut."""
    acc = {} if acc is None else acc
    if noeud["feuille"]:
        return acc
    a = noeud["attribut"]
    acc[a] = acc.get(a, 0.0) + noeud["gain"] * noeud["n"]
    for enfant in (noeud["enfants"].values() if noeud["type"] == "cat"
                   else (noeud["gauche"], noeud["droite"])):
        importance(enfant, acc)
    return acc


# ======================================================================
# 5. RAPPORT COMPLET
# ======================================================================

def lancer_arbre(visites, ventes, sessions, dossier="data", max_prof=3, graine=1):
    jeu = construire_jeu(visites, ventes, sessions)
    apprentissage, test = separer(jeu, graine=graine)
    eff = compter(apprentissage)
    n = len(apprentissage)

    print("=" * 72)
    print("ARBRE DE DÉCISION : la session finit-elle par un achat ?")
    print("Apprentissage : %d sessions | Test : %d sessions" % (n, len(test)))
    print("Achats à l'apprentissage : %d Oui / %d Non  ->  entropie initiale H(S) = %.3f"
          % (eff["Oui"], eff["Non"], entropie(eff)))

    print("\nGain d'information de chaque attribut à la racine :")
    gains = gain_par_attribut(apprentissage, ATTR_CAT)
    for a, (g, s) in sorted(gains.items(), key=lambda x: -x[1][0]):
        extra = "   (meilleur seuil : %g)" % s if s is not None else ""
        print("  %-13s gain = %.4f%s" % (a, g, extra))
    print("  -> la racine de l'arbre est l'attribut au gain maximal.\n")

    arbre = construire(apprentissage, ATTR_CAT, max_prof=max_prof)
    print("ARBRE (profondeur max = %d)\n" % max_prof)
    afficher_arbre(arbre)

    print("\nRÈGLES LISIBLES (triées par taux d'achat décroissant)\n")
    afficher_regles(arbre)

    base = max(compter(test).values()) / float(len(test))
    res_test = evaluer(arbre, test)
    res_app = evaluer(arbre, apprentissage)
    print("ÉVALUATION SUR LE JEU DE TEST")
    print("                 prévu Oui   prévu Non")
    print("  réel Oui    %9d   %9d" % (res_test["vp"], res_test["fn"]))
    print("  réel Non    %9d   %9d" % (res_test["fp"], res_test["vn"]))
    print("  exactitude %.1f %%  | précision %.1f %%  | rappel %.1f %%"
          % (100 * res_test["exactitude"], 100 * res_test["precision"], 100 * res_test["rappel"]))
    print("  référence « toujours prédire la classe majoritaire » : %.1f %%" % (100 * base))
    print("  exactitude à l'apprentissage : %.1f %%\n" % (100 * res_app["exactitude"]))

    print("ATTRIBUTS LES PLUS UTILES (gain x effectif)")
    for a, v in sorted(importance(arbre).items(), key=lambda x: -x[1]):
        print("  %-13s %.1f" % (a, v))

    print("\nPROFONDEUR ET SURAPPRENTISSAGE")
    print("  profondeur   apprentissage      test")
    for p in range(1, 9):
        a = construire(apprentissage, ATTR_CAT, max_prof=p, min_ech=2)
        print("  %5d        %9.1f %%   %7.1f %%"
              % (p, 100 * evaluer(a, apprentissage)["exactitude"], 100 * evaluer(a, test)["exactitude"]))
    print("  (quand l'écart apprentissage/test grandit, l'arbre apprend le bruit)\n")

    chemin = os.path.join(dossier, "arbre.json")
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(arbre, f, ensure_ascii=False, indent=1)
    print("Arbre sauvegardé dans %s\n" % chemin)
    return arbre


# ======================================================================
# 6. TEST D'UNE SESSION À LA MAIN
# ======================================================================

OPTIONS = {"Appareil": ["Mobile", "PC", "Tablette"],
           "Source": ["Direct", "Recherche", "Email"],
           "Region": ["Centre", "Est", "Ouest"],
           "Panier": ["Oui", "Non"],
           "CategorieVue": ["Informatique", "Electronique", "Telephonie"]}


def tester_session(arbre):
    print("\nDécris une session, l'arbre prédit si elle finira par un achat.")
    ligne = {}
    for a in ATTR_CAT:
        opts = OPTIONS[a]
        print("%s : %s" % (a, " / ".join("%d=%s" % (i + 1, o) for i, o in enumerate(opts))))
        rep = input("  choix [1] : ").strip()
        ligne[a] = opts[int(rep) - 1] if rep.isdigit() and 1 <= int(rep) <= len(opts) else opts[0]
    for a, defaut in (("NbPages", 5), ("DureeTotale", 300)):
        rep = input("%s [%d] : " % (a, defaut)).strip()
        ligne[a] = int(rep) if rep.isdigit() else defaut
    classe, p = predire(arbre, ligne)
    print("\n=> Prédiction : Achat = %s  (%.0f %% des sessions semblables ont acheté)\n"
          % (classe, 100 * p))


if __name__ == "__main__":
    import oad_chargeur as etl
    ven, vis, _, ses = etl.charger_entrepot("xml")
    lancer_arbre(vis, ven, ses)