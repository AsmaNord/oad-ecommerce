# -*- coding: utf-8 -*-
"""
Couche JSON de l'OAD : transforme les résultats de tes programmes en dictionnaires
prêts à être envoyés à la page web (serveur.py les appellera à la demande).

Chaque fonction :
  - reçoit l'entrepôt E (créé par charger()) et des paramètres choisis dans l'interface ;
  - VÉRIFIE les paramètres (ValueError avec un message clair en français) ;
  - renvoie un dictionnaire sérialisable en JSON.

Lancement seul :  python export_json.py   -> écrit des exemples dans data/export/
"""
import json
import os
import sys

import oad_chargeur as etl
import oad
import arbre as arb
import analyse_avancee as av

SORTIE = os.path.join(etl.DOSSIER, "export")
CRITERES_GROUPAGE = dict(oad.CRITERES)
CRITERES_GROUPAGE["profil"] = ("Profil client (sessions, durée, achats, CA)", av.VARIABLES_PROFIL)


# ----------------------------------------------------------------------
# Chargement (une seule fois ; le serveur garde E en mémoire)
# ----------------------------------------------------------------------
def charger(format_="xml"):
    ventes, visites, dim, sessions = etl.charger_entrepot(format_)
    return {"format": format_, "ventes": ventes, "visites": visites,
            "clients": dim["clients"], "sessions": sessions, "_cache": {}}


def valeurs_axe(E, magasin, axe):
    return sorted({str(f[axe]) for f in E[magasin]})


# ----------------------------------------------------------------------
# Métadonnées : de quoi remplir les listes déroulantes de la page
# ----------------------------------------------------------------------
def meta(E):
    magasins = {}
    for nom, cfg in oad.MAGASINS.items():
        valeurs = {a: valeurs_axe(E, nom, a) for a in cfg["axes"]}
        magasins[nom] = {"axes": cfg["axes"], "mesures": cfg["mesures"],
                         "defaut": list(cfg["defaut"]),
                         "valeurs": {a: v for a, v in valeurs.items() if len(v) <= 40}}
    return {
        "format": E["format"],
        "entrepot": {"ventes": len(E["ventes"]), "visites": len(E["visites"]),
                     "clients": len(E["clients"]), "sessions": len(E["sessions"])},
        "hierarchie_temps": oad.HIERARCHIE_TEMPS,
        "magasins": magasins,
        "criteres_groupage": {c: {"titre": t, "variables": v} for c, (t, v) in CRITERES_GROUPAGE.items()},
        "session": {"categoriel": arb.OPTIONS, "numerique": ["NbPages", "DureeTotale"]},
    }


# ----------------------------------------------------------------------
# 1. OLAP
# ----------------------------------------------------------------------
def _verifier_olap(magasin, ligne, colonne, mesure, filtres):
    if magasin not in oad.MAGASINS:
        raise ValueError("Magasin inconnu : %s (ventes ou visites)." % magasin)
    cfg = oad.MAGASINS[magasin]
    for nom, val, liste in (("ligne", ligne, cfg["axes"]), ("colonne", colonne, cfg["axes"]),
                            ("mesure", mesure, cfg["mesures"])):
        if val not in liste:
            raise ValueError("%s invalide pour le magasin %s : %s." % (nom.capitalize(), magasin, val))
    if ligne == colonne:
        raise ValueError("Choisis deux axes différents pour les lignes et les colonnes.")
    for a in filtres:
        if a not in cfg["axes"]:
            raise ValueError("Impossible de filtrer sur %s dans le magasin %s." % (a, magasin))


def olap(E, magasin, ligne, colonne, mesure, filtres=None, limite=200):
    """Cube en 2D (tableau croisé) avec totaux, comme la fig. 5.6 du papier."""
    filtres = {a: str(v) for a, v in (filtres or {}).items() if v not in (None, "")}
    _verifier_olap(magasin, ligne, colonne, mesure, filtres)
    faits = oad.coupe(E[magasin], **filtres) if filtres else E[magasin]
    agg = oad.agreger(faits, [ligne, colonne], mesure)
    lignes = sorted({k[0] for k in agg}, key=str)
    colonnes = sorted({k[1] for k in agg}, key=str)
    cellules = [[agg.get((l, c), 0) for c in colonnes] for l in lignes]
    tot_l = [sum(r) for r in cellules]
    tot_c = [sum(cellules[i][j] for i in range(len(lignes))) for j in range(len(colonnes))]
    tronque = len(lignes) > limite
    if tronque:
        lignes, cellules = lignes[:limite], cellules[:limite]
        tot_l_aff = tot_l[:limite]
    else:
        tot_l_aff = tot_l
    return {"magasin": magasin, "ligne": ligne, "colonne": colonne, "mesure": mesure,
            "filtres": filtres, "nb_faits": len(faits),
            "lignes": [str(x) for x in lignes], "colonnes": [str(x) for x in colonnes],
            "cellules": cellules, "total_lignes": tot_l_aff, "total_colonnes": tot_c,
            "total": sum(tot_c), "tronque": tronque,
            "peut_plier": bool(oad.monter(colonne) or oad.monter(ligne)),
            "peut_deplier": bool(oad.descendre(colonne) or oad.descendre(ligne))}


def operation_olap(magasin, ligne, colonne, operation):
    """Applique pliage / dépliage / rotation aux axes (même logique que le menu console).
    Renvoie (ligne, colonne)."""
    if operation == "rotation":
        return colonne, ligne
    if operation in ("plier", "deplier"):
        f = oad.monter if operation == "plier" else oad.descendre
        if f(colonne):
            return ligne, f(colonne)
        if f(ligne):
            return f(ligne), colonne
        raise ValueError("Aucun axe temporel à plier/déplier : mets un niveau de temps "
                         "(Jour, Mois, Trimestre, Semestre, An) en ligne ou en colonne.")
    raise ValueError("Opération inconnue : %s (plier, deplier, rotation)." % operation)


# ----------------------------------------------------------------------
# 2. Groupage
# ----------------------------------------------------------------------
def _vecteurs(E, critere):
    if critere == "profil":
        return av.vecteurs_profil(E["ventes"], E["visites"], E["clients"])
    return oad.construire_vecteurs(critere, E["ventes"], E["visites"], E["clients"])


def groupage(E, critere, k, graine=0, normaliser=False, essais=1):
    """Groupage des clients (fig. 4.12). essais > 1 : garde le meilleur de plusieurs lancements."""
    if critere not in CRITERES_GROUPAGE:
        raise ValueError("Critère inconnu : %s." % critere)
    n = len(E["clients"])
    if not isinstance(k, int) or not 1 <= k <= n:
        raise ValueError("k doit être un entier compris entre 1 et %d." % n)
    vecteurs = _vecteurs(E, critere)
    utilises = av.normaliser(vecteurs)[0] if normaliser else vecteurs
    if essais > 1:
        groupes, _ = av.kmeans_multi(utilises, k, essais)
        iterations = None
    else:
        groupes, iterations = oad.groupage(utilises, k, graine)
    titre, variables = CRITERES_GROUPAGE[critere]
    sortie, inertie_tot = [], 0.0
    for g, membres in enumerate(groupes, 1):
        if not membres:
            sortie.append({"numero": g, "nb": 0, "centre": [], "inertie": 0.0, "clients": []})
            continue
        pts = [vecteurs[i] for i in membres]
        centre = oad.barycentre(pts)
        inr = oad.inertie([utilises[i] for i in membres], oad.barycentre([utilises[i] for i in membres]))
        inertie_tot += inr * len(membres) / n
        sortie.append({"numero": g, "nb": len(membres),
                       "pourcentage": round(100.0 * len(membres) / n, 1),
                       "centre": [round(c, 2) for c in centre], "inertie": round(inr, 4),
                       "clients": [{"NumCli": i, "NomCli": E["clients"][i]["NomCli"]} for i in membres]})
    return {"critere": critere, "titre": titre, "variables": variables, "k": k,
            "graine": graine, "normalise": bool(normaliser), "essais": essais,
            "iterations": iterations, "inertie_intra": round(inertie_tot, 4), "groupes": sortie}


def coude(E, kmax=8, essais=10):
    """Coude + silhouette sur le profil client normalisé."""
    if not isinstance(kmax, int) or not 2 <= kmax <= 15:
        raise ValueError("k maximal : entier entre 2 et 15.")
    cle = ("coude", kmax, essais)
    if cle not in E["_cache"]:
        norm = av.normaliser(av.vecteurs_profil(E["ventes"], E["visites"], E["clients"]))[0]
        E["_cache"][cle] = av.courbe_coude(norm, kmax, essais)
    courbe = E["_cache"][cle]
    return {"courbe": [{"k": k, "inertie": round(i, 4),
                        "silhouette": None if s is None else round(s, 4)} for k, i, s in courbe],
            "k_conseille": av.choisir_k(courbe)}


# ----------------------------------------------------------------------
# 3. Arbre de décision
# ----------------------------------------------------------------------
def _jeu(E, graine):
    cle = ("jeu", graine)
    if cle not in E["_cache"]:
        jeu = arb.construire_jeu(E["visites"], E["ventes"], E["sessions"])
        E["_cache"][cle] = arb.separer(jeu, graine=graine)
    return E["_cache"][cle]


def _arbre(E, max_prof, graine):
    cle = ("arbre", max_prof, graine)
    if cle not in E["_cache"]:
        app, _ = _jeu(E, graine)
        E["_cache"][cle] = arb.construire(app, arb.ATTR_CAT, max_prof=max_prof)
    return E["_cache"][cle]


def _verifier_prof(max_prof):
    if not isinstance(max_prof, int) or not 1 <= max_prof <= 8:
        raise ValueError("La profondeur maximale doit être un entier entre 1 et 8.")


def arbre(E, max_prof=3, graine=1, avec_profondeurs=False):
    """Arbre de décision : arbre, règles SI/ALORS, évaluation, gains, importance."""
    _verifier_prof(max_prof)
    app, test = _jeu(E, graine)
    noeud = _arbre(E, max_prof, graine)
    eff = arb.compter(app)
    regles = []
    for conds, f in arb.regles(noeud):
        n = sum(f["effectifs"].values())
        regles.append({"conditions": conds, "classe": f["classe"], "n": n,
                       "taux_achat": round(f["effectifs"].get("Oui", 0) / n, 4)})
    regles.sort(key=lambda r: -r["taux_achat"])
    gains = arb.gain_par_attribut(app, arb.ATTR_CAT)
    sortie = {
        "max_prof": max_prof, "n_apprentissage": len(app), "n_test": len(test),
        "entropie_initiale": round(arb.entropie(eff), 4), "effectifs": dict(eff),
        "gains": [{"attribut": a, "gain": round(g, 4), "seuil": s}
                  for a, (g, s) in sorted(gains.items(), key=lambda x: -x[1][0])],
        "arbre": noeud, "regles": regles,
        "evaluation": {k: (round(v, 4) if isinstance(v, float) else v)
                       for k, v in arb.evaluer(noeud, test).items()},
        "reference": round(max(arb.compter(test).values()) / float(len(test)), 4),
        "exactitude_apprentissage": round(arb.evaluer(noeud, app)["exactitude"], 4),
        "importance": {a: round(v, 2) for a, v in arb.importance(noeud).items()},
    }
    if avec_profondeurs:
        tab = []
        for p in range(1, 9):
            a = arb.construire(app, arb.ATTR_CAT, max_prof=p, min_ech=2)
            tab.append({"profondeur": p, "apprentissage": round(arb.evaluer(a, app)["exactitude"], 4),
                        "test": round(arb.evaluer(a, test)["exactitude"], 4)})
        sortie["profondeurs"] = tab
    return sortie


def predire_session(E, session, max_prof=3, graine=1):
    """Prédit si une session décrite à la main finira par un achat."""
    _verifier_prof(max_prof)
    ligne = {}
    for a, options in arb.OPTIONS.items():
        if session.get(a) not in options:
            raise ValueError("%s : choisis parmi %s." % (a, ", ".join(options)))
        ligne[a] = session[a]
    for a in arb.ATTR_NUM:
        v = session.get(a)
        if isinstance(v, bool) or not isinstance(v, int) or not 0 <= v <= 100000:
            raise ValueError("%s : entier positif attendu." % a)
        ligne[a] = v
    classe, p = arb.predire(_arbre(E, max_prof, graine), ligne)
    return {"classe": classe, "probabilite_achat": round(p, 4), "session": ligne}


# ----------------------------------------------------------------------
# 4. RFM et règles d'association
# ----------------------------------------------------------------------
def rfm(E):
    lignes, ref = av.calcul_rfm(E["ventes"], E["clients"])
    segs = {}
    for l in lignes:
        segs.setdefault(l["Segment"], []).append(l)
    resume = []
    for nom, ls in segs.items():
        ach = [l for l in ls if l["Recence"] != ""]
        moy = lambda cle: round(sum(l[cle] for l in ach) / len(ach), 1) if ach else 0
        resume.append({"segment": nom, "nb": len(ls), "recence_moy": moy("Recence"),
                       "frequence_moy": moy("Frequence"), "montant_moy": moy("Montant"),
                       "ca_total": sum(l["Montant"] for l in ls)})
    resume.sort(key=lambda s: -s["ca_total"])
    return {"date_reference": str(ref), "segments": resume, "clients": lignes}


def regles_association(E, niveau="session", support=0.01, confiance=0.15, top=50):
    if niveau not in ("session", "client"):
        raise ValueError("Niveau de panier : session ou client.")
    if not 0.001 <= support <= 1 or not 0.01 <= confiance <= 1:
        raise ValueError("Support entre 0,001 et 1 ; confiance entre 0,01 et 1.")
    lp = av.paniers(E["ventes"], niveau)
    regles = av.regles_association(av.apriori(lp, support, 2), confiance)
    return {"niveau": niveau, "support_min": support, "confiance_min": confiance,
            "nb_paniers": len(lp), "nb_regles": len(regles),
            "regles": [{"si": r["si"], "alors": r["alors"], "support": round(r["support"], 4),
                        "confiance": round(r["confiance"], 4), "lift": round(r["lift"], 3)}
                       for r in regles[:top]]}


# ----------------------------------------------------------------------
# Export de fichiers d'exemple
# ----------------------------------------------------------------------
def ecrire(nom, objet):
    os.makedirs(SORTIE, exist_ok=True)
    chemin = os.path.join(SORTIE, nom)
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(objet, f, ensure_ascii=False, indent=1)
    print("  %-26s %7.1f Ko" % (nom, os.path.getsize(chemin) / 1024))


def main():
    E = charger("csv" if "csv" in sys.argv else "xml")
    print("Export JSON dans %s :" % SORTIE)
    ecrire("meta.json", meta(E))
    for m in oad.MAGASINS:
        l, c, me = oad.MAGASINS[m]["defaut"]
        ecrire("olap_%s.json" % m, olap(E, m, l, c, me))
    for crit in CRITERES_GROUPAGE:
        ecrire("groupage_%s.json" % crit, groupage(E, crit, 3, normaliser=(crit == "profil")))
    ecrire("coude.json", coude(E))
    ecrire("arbre.json", arbre(E, avec_profondeurs=True))
    ecrire("rfm.json", rfm(E))
    ecrire("regles_session.json", regles_association(E, "session"))
    ecrire("regles_client.json", regles_association(E, "client", 0.10, 0.5))


if __name__ == "__main__":
    main()