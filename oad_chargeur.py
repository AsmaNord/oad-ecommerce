# -*- coding: utf-8 -*-
"""
ETL de l'OAD (fig. 5.1 du papier SETIT 2005) :
  fichiers du site (XML ou CSV)  ->  conversion  ->  magasins de données.

Python pur, bibliothèque standard uniquement.
Les deux formats donnent exactement la même liste de lignes.

Test :  python oad_chargeur.py
"""
import csv
import os
import xml.etree.ElementTree as ET

DOSSIER = "data"

# Champs à convertir en entier (tout le reste reste du texte)
NUMERIQUES = {"NumVisite", "NumCli", "NumPro", "NumFou", "NumPage",
              "Quantite", "Duree", "PrixUnite"}


def convertir(ligne):
    """Texte -> entier pour les champs numériques."""
    return {k: (int(v) if k in NUMERIQUES else v) for k, v in ligne.items()}


# ----------------------------------------------------------------------
# Lecture des fichiers
# ----------------------------------------------------------------------
def lire_csv(chemin):
    with open(chemin, newline="", encoding="utf-8") as f:
        return [convertir(l) for l in csv.DictReader(f)]


def lire_xml(chemin):
    """<racine><element><Champ>valeur</Champ>...</element>...</racine>"""
    racine = ET.parse(chemin).getroot()
    return [convertir({champ.tag: (champ.text or "") for champ in element})
            for element in racine]


def lire_faits(nom, format_):
    """nom = 'ventes' ou 'visites' ; format_ = 'csv' ou 'xml'."""
    if format_ not in ("csv", "xml"):
        raise ValueError("Format inconnu : %s (csv ou xml)" % format_)
    chemin = os.path.join(DOSSIER, "%s.%s" % (nom, format_))
    if not os.path.exists(chemin):
        raise FileNotFoundError("Fichier introuvable : %s (lancer genere_donnees.py)" % chemin)
    return lire_xml(chemin) if format_ == "xml" else lire_csv(chemin)


def charger_dimensions():
    """Renvoie des dictionnaires {numéro: ligne} pour chaque dimension."""
    def par_cle(nom, cle):
        lignes = lire_csv(os.path.join(DOSSIER, nom))
        return {l[cle]: l for l in lignes}
    return {
        "clients": par_cle("clients.csv", "NumCli"),
        "produits": par_cle("produits.csv", "NumPro"),
        "fournisseurs": par_cle("fournisseurs.csv", "NumFou"),
        "pages": par_cle("pages.csv", "NumPage"),
    }


def charger_sessions():
    return lire_csv(os.path.join(DOSSIER, "sessions.csv"))


# ----------------------------------------------------------------------
# Dimension Temps
# ----------------------------------------------------------------------
def niveaux_temps(jour):
    """Jour -> Mois -> Trimestre -> Semestre -> An."""
    an, mois, _ = (int(x) for x in jour.split("-"))
    return {
        "Jour": jour,
        "Mois": "%d-%02d" % (an, mois),
        "Trimestre": "%d-T%d" % (an, (mois - 1) // 3 + 1),
        "Semestre": "%d-S%d" % (an, (mois - 1) // 6 + 1),
        "An": str(an),
    }


# ----------------------------------------------------------------------
# Magasins de données (jointure en étoile, fig. 4.10 et 4.11)
# ----------------------------------------------------------------------
def attributs_client(dim, num_cli):
    c = dim["clients"][num_cli]
    return {"NumCli": num_cli, "NomCli": c["NomCli"], "VilleCli": c["VilleCli"],
            "RegionCli": c["RegionCli"], "PaysCli": c["PaysCli"]}


def construire_magasin_ventes(dim, ventes):
    magasin = []
    for v in ventes:
        p = dim["produits"][v["NumPro"]]
        f = dim["fournisseurs"][v["NumFou"]]
        ligne = attributs_client(dim, v["NumCli"])
        ligne.update({
            "NumVisite": v["NumVisite"], "NumPro": v["NumPro"],
            "Type": p["Type"], "Categorie": p["Categorie"],
            "NomFou": f["NomFou"], "VilleFou": f["VilleFou"],
            "RegionFou": f["RegionFou"], "PaysFou": f["PaysFou"],
            "Quantite": v["Quantite"],
            "PrixTotal": v["Quantite"] * p["PrixUnite"],
        })
        ligne.update(niveaux_temps(v["Jour"]))
        magasin.append(ligne)
    return magasin


def construire_magasin_visites(dim, visites):
    magasin = []
    for v in visites:
        pg = dim["pages"][v["NumPage"]]
        ligne = attributs_client(dim, v["NumCli"])
        ligne.update({
            "NumVisite": v["NumVisite"], "NumPage": v["NumPage"],
            "TypePage": pg["TypePage"], "CategoriePage": pg["CategoriePage"],
            "Duree": v["Duree"], "NbVisites": 1,
        })
        ligne.update(niveaux_temps(v["Jour"]))
        magasin.append(ligne)
    return magasin


def charger_entrepot(format_="xml"):
    """Point d'entrée : lit les fichiers et renvoie (ventes, visites, dim, sessions)."""
    dim = charger_dimensions()
    ventes = construire_magasin_ventes(dim, lire_faits("ventes", format_))
    visites = construire_magasin_visites(dim, lire_faits("visites", format_))
    return ventes, visites, dim, charger_sessions()


# ----------------------------------------------------------------------
# Test : XML et CSV doivent donner le même entrepôt
# ----------------------------------------------------------------------
if __name__ == "__main__":
    v_xml, vis_xml, dim, sessions = charger_entrepot("xml")
    v_csv, vis_csv, _, _ = charger_entrepot("csv")

    print("Ventes   : %d lignes (XML) / %d lignes (CSV)" % (len(v_xml), len(v_csv)))
    print("Visites  : %d lignes (XML) / %d lignes (CSV)" % (len(vis_xml), len(vis_csv)))
    print("XML == CSV (ventes)  :", v_xml == v_csv)
    print("XML == CSV (visites) :", vis_xml == vis_csv)
    print("CA total : %d DA" % sum(l["PrixTotal"] for l in v_xml))
    print("Sessions : %d" % len(sessions))
    print("\nPremière vente :")
    for k, val in v_xml[0].items():
        print("  %-10s %s" % (k, val))