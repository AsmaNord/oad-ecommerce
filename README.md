# OAD e-commerce : outil d'aide à la décision

Implémentation en Python pur (bibliothèque standard, aucune installation) de l'article
« Conception d'un outil décisionnel pour la gestion de la relation client dans un site
de e-commerce » (Selmoune, Boukhedouma, Alimazighi, SETIT 2005), avec des extensions.

## Contenu
- OLAP sur deux magasins (ventes, visites) : pliage, dépliage, rotation, coupe
- Groupage des clients (algorithme de la fig. 4.12), normalisation, choix de k (coude, silhouette)
- Arbre de décision (entropie, gain d'information) : prédire si une session finit par un achat
- Segmentation RFM et règles d'association (Apriori)
- Interface web rétro (serveur local)

## Utilisation (Python 3.9 ou plus)
1. `python3 genere_donnees.py`   (crée le dossier data/ : XML et CSV)
2. `python3 oad.py`              (menu console) ou `python3 oad.py demo`
3. `python3 serveur.py`          (interface web sur http://localhost:8000)

Les données sont fictives (graine fixe SEED = 42). Ajouter `csv` à `oad.py` ou
`serveur.py` pour lire les fichiers CSV au lieu du XML.



9oubla 9oubla :3