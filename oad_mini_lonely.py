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

def construire_magasin_vente():
    resultat=[]
    for num_cli, num_pro, num_fou, jour, qte in VENTES:

        NomCli,VilleCli,RegionCli,PaysCli = CLIENTS[num_cli]

        Type, Categorie, PrixUnite = PRODUITS[num_pro]

        NomFou, VilleFou, RegionFou, PaysFou = FOURNISSEURS[num_fou]

        ligne = {"NumCli":num_cli, "NumPro":num_pro, "NumFou":num_fou, "Quantite":qte, "VilleCli":VilleCli, "RegionCli":RegionCli, "NomCli":NomCli, "PaysCli":PaysCli, "Type":Type, "Categorie":Categorie, "PrixTotal":qte*PrixUnite, "NomFou":NomFou, "VilleFou": VilleFou, "RegionFou":RegionFou, "PaysFou":PaysFou,
        }
        ligne.update(niveaux_temps(jour)) #niveaux_temps retrourne un dictionnaire en l'ajoute à la fin du dictionnaire "ligne"
        resultat.append(ligne)
    return resultat

def niveaux_temps(jour):
    An, mois, _  = jour.split("-")
    return{
        "Jour": jour,
        "Mois": f"{An}-{mois}",
        "Trimestre": f"{An}-T{((int(mois) - 1) // 3) + 1}",
        "Semestre": f"{An}-S{((int(mois) - 1) // 6) + 1}",
        "An": An
    }

def agreger(faits, axes, mesure):
    resultat = {}
    for f in faits:
        cle = tuple(f[a] for a in axes)
        resultat[cle] = resultat.get(cle, 0) + f[mesure]
    return resultat

def coupe(faits, **conditions):
    garde = []
    for f in faits:
        if all(f[axe] == valeur for axe, valeur in conditions.items()):
            garde.append(f)
    return garde

#def afficher_pivot(faits,ligne,colonne,mesure):


ventes = construire_magasin_vente()
print(ventes[0])
print(len(ventes))

r = agreger(ventes, ["Categorie"], "Quantite")
print(r)
print(sum(r.values()), sum(f["Quantite"] for f in ventes))   # doivent être égaux
print(agreger(ventes, ["Categorie", "Trimestre"], "Quantite"))
print(agreger(ventes, ["Categorie", "Mois"], "Quantite"))     # drill-down
print(agreger(ventes, ["Categorie", "An"], "Quantite"))       # roll-up

print(len(coupe(ventes, Categorie="Telephonie")))
print(agreger(coupe(ventes, Categorie="Telephonie"), ["RegionCli"], "PrixTotal"))
print(len(coupe(ventes)))