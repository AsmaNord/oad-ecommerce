# -*- coding: utf-8 -*-
"""
Générateur de données fictives pour l'OAD e-commerce (SETIT 2005).

Simule ce que produirait le site marchand (fig. 5.1 du papier) :
  - dimensions : clients, produits, fournisseurs, pages  -> CSV
  - faits      : ventes, visites                         -> CSV et XML
  - sessions   : une ligne par session de navigation     -> CSV
    (sert plus tard à l'arbre de décision : la session s'est-elle
     terminée par un achat ?)

Les résultats sont reproductibles grâce à la graine fixe (SEED).
Python pur, bibliothèque standard uniquement.

Lancement :  python genere_donnees.py
"""
import csv
import os
import random
import xml.etree.ElementTree as ET
from datetime import date, timedelta

SEED = 42
NB_CLIENTS = 200
NB_SESSIONS = 3000
DOSSIER = "data"

random.seed(SEED)

# ----------------------------------------------------------------------
# Dimensions
# ----------------------------------------------------------------------
VILLES = [("Alger", "Centre"), ("Blida", "Centre"), ("Tizi Ouzou", "Centre"),
          ("Oran", "Ouest"), ("Tlemcen", "Ouest"), ("Mostaganem", "Ouest"),
          ("Constantine", "Est"), ("Annaba", "Est"), ("Sétif", "Est"), ("Batna", "Est")]

PRENOMS = ["Anna", "Karim", "Lina", "Yacine", "Sara", "Omar", "Nadia", "Samir",
           "Imane", "Rachid", "Meriem", "Walid", "Amine", "Yasmine", "Sofiane",
           "Hanane", "Mehdi", "Katia", "Bilal", "Rania", "Farid", "Souad"]
NOMS = ["Benali", "Haddad", "Meziane", "Toumi", "Cherif", "Brahimi", "Ziani",
        "Khelifi", "Amrani", "Saidi", "Boudiaf", "Mansouri", "Belkacem",
        "Hamidi", "Slimani", "Rahmani", "Bouzid", "Kaci", "Azzouz", "Ferhat"]

# NumPro : (Type, Categorie, PrixUnite en DA)
PRODUITS = {
    1: ("Laptop", "Informatique", 90000), 2: ("Souris", "Informatique", 2000),
    3: ("Clavier", "Informatique", 3500), 4: ("Ecran", "Informatique", 25000),
    5: ("Television", "Electronique", 60000), 6: ("Enceinte", "Electronique", 12000),
    7: ("Casque", "Electronique", 8000), 8: ("Appareil photo", "Electronique", 45000),
    9: ("Smartphone", "Telephonie", 55000), 10: ("Chargeur", "Telephonie", 2500),
    11: ("Coque", "Telephonie", 1500), 12: ("Tablette", "Telephonie", 40000),
}
FOURNISSEURS = {1: ("TechDZ", "Oran", "Ouest", "Algérie"),
                2: ("ElecPlus", "Alger", "Centre", "Algérie"),
                3: ("MobiStore", "Constantine", "Est", "Algérie")}
CATEGORIES = ["Informatique", "Electronique", "Telephonie"]
FOU_PAR_CAT = {"Informatique": 1, "Electronique": 2, "Telephonie": 3}
PAGE_CATALOGUE = {"Informatique": 2, "Electronique": 3, "Telephonie": 4}
PAGES = {1: ("Accueil", "General"), 2: ("Catalogue", "Informatique"),
         3: ("Catalogue", "Electronique"), 4: ("Catalogue", "Telephonie"),
         5: ("Panier", "General")}


def generer_clients():
    """Chaque client a une catégorie préférée (utile pour le groupage)."""
    clients = {}
    for num in range(1, NB_CLIENTS + 1):
        ville, region = random.choice(VILLES)
        nom = "%s %s" % (random.choice(PRENOMS), random.choice(NOMS))
        clients[num] = {"NumCli": num, "NomCli": nom, "VilleCli": ville,
                        "RegionCli": region, "PaysCli": "Algérie",
                        "Preference": random.choice(CATEGORIES)}
    return clients


# ----------------------------------------------------------------------
# Sessions, visites, ventes
# ----------------------------------------------------------------------
def generer_faits(clients):
    debut = date(2025, 1, 1)
    sessions, visites, ventes = [], [], []

    for num_session in range(1, NB_SESSIONS + 1):
        cli = clients[random.randint(1, NB_CLIENTS)]
        jour = (debut + timedelta(days=random.randint(0, 364))).isoformat()
        appareil = random.choices(["Mobile", "PC", "Tablette"], [50, 40, 10])[0]
        source = random.choices(["Direct", "Recherche", "Email"], [40, 40, 20])[0]

        # catégorie regardée : la préférée dans 80 % des cas
        categorie = cli["Preference"] if random.random() < 0.8 else random.choice(CATEGORIES)

        pages_vues = []
        if random.random() < 0.7:
            pages_vues.append(1)
        for _ in range(random.randint(1, 5)):
            pages_vues.append(PAGE_CATALOGUE[categorie])
        p_panier = 0.5 if source == "Email" else 0.3
        a_panier = random.random() < p_panier
        if a_panier:
            pages_vues.append(5)

        duree_totale = 0
        for page in pages_vues:
            duree = random.randint(10, 60) if page in (1, 5) else random.randint(30, 260)
            duree_totale += duree
            visites.append({"NumVisite": num_session, "NumCli": cli["NumCli"],
                            "NumPage": page, "Jour": jour, "Duree": duree})

        # probabilité d'achat : dépend de la session (c'est ce que l'arbre devra retrouver)
        p = 0.60 if a_panier else 0.04
        if duree_totale > 400:
            p += 0.15
        if source == "Email":
            p += 0.10
        if appareil == "Mobile":
            p -= 0.10
        p = max(0.01, min(0.95, p))
        achete = random.random() < p

        sessions.append({"NumVisite": num_session, "NumCli": cli["NumCli"], "Jour": jour,
                         "Appareil": appareil, "Source": source})

        if achete:
            produits_cat = [n for n, v in PRODUITS.items() if v[1] == categorie]
            for num_pro in random.sample(produits_cat, random.randint(1, 2)):
                prix = PRODUITS[num_pro][2]
                qte = random.randint(1, 5) if prix < 10000 else random.randint(1, 2)
                ventes.append({"NumVisite": num_session, "NumCli": cli["NumCli"],
                               "NumPro": num_pro, "NumFou": FOU_PAR_CAT[categorie],
                               "Jour": jour, "Quantite": qte})
    return sessions, visites, ventes


# ----------------------------------------------------------------------
# Écriture des fichiers
# ----------------------------------------------------------------------
def ecrire_csv(nom, champs, lignes):
    chemin = os.path.join(DOSSIER, nom)
    with open(chemin, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=champs)
        w.writeheader()
        w.writerows(lignes)
    print("  %-18s %5d lignes" % (nom, len(lignes)))


def ecrire_xml(nom, racine, element, champs, lignes):
    """Format du site marchand : <ventes><vente><NumCli>..</NumCli>...</vente>..."""
    root = ET.Element(racine)
    for ligne in lignes:
        el = ET.SubElement(root, element)
        for c in champs:
            ET.SubElement(el, c).text = str(ligne[c])
    arbre = ET.ElementTree(root)
    ET.indent(arbre, space="  ")
    arbre.write(os.path.join(DOSSIER, nom), encoding="utf-8", xml_declaration=True)
    print("  %-18s %5d lignes" % (nom, len(lignes)))


def main():
    os.makedirs(DOSSIER, exist_ok=True)
    clients = generer_clients()
    sessions, visites, ventes = generer_faits(clients)

    print("Dimensions (CSV) :")
    ecrire_csv("clients.csv",
               ["NumCli", "NomCli", "VilleCli", "RegionCli", "PaysCli"],
               [{k: c[k] for k in ("NumCli", "NomCli", "VilleCli", "RegionCli", "PaysCli")}
                for c in clients.values()])
    ecrire_csv("produits.csv", ["NumPro", "Type", "Categorie", "PrixUnite"],
               [{"NumPro": n, "Type": v[0], "Categorie": v[1], "PrixUnite": v[2]}
                for n, v in PRODUITS.items()])
    ecrire_csv("fournisseurs.csv", ["NumFou", "NomFou", "VilleFou", "RegionFou", "PaysFou"],
               [{"NumFou": n, "NomFou": v[0], "VilleFou": v[1], "RegionFou": v[2], "PaysFou": v[3]}
                for n, v in FOURNISSEURS.items()])
    ecrire_csv("pages.csv", ["NumPage", "TypePage", "CategoriePage"],
               [{"NumPage": n, "TypePage": v[0], "CategoriePage": v[1]}
                for n, v in PAGES.items()])

    print("Faits (CSV + XML) :")
    ch_v = ["NumVisite", "NumCli", "NumPro", "NumFou", "Jour", "Quantite"]
    ch_vi = ["NumVisite", "NumCli", "NumPage", "Jour", "Duree"]
    ecrire_csv("ventes.csv", ch_v, ventes)
    ecrire_xml("ventes.xml", "ventes", "vente", ch_v, ventes)
    ecrire_csv("visites.csv", ch_vi, visites)
    ecrire_xml("visites.xml", "visites", "visite", ch_vi, visites)

    print("Sessions (CSV) :")
    ecrire_csv("sessions.csv", ["NumVisite", "NumCli", "Jour", "Appareil", "Source"], sessions)

    nb_achats = len({v["NumVisite"] for v in ventes})
    print("\nSessions avec achat : %d / %d (%.0f %%)"
          % (nb_achats, len(sessions), 100.0 * nb_achats / len(sessions)))


if __name__ == "__main__":
    main()