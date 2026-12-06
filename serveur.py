# -*- coding: utf-8 -*-
"""Serveur local de l'OAD (bibliothèque standard). Lancement : python serveur.py [csv]
Puis ouvrir http://localhost:8000 (s'ouvre tout seul)."""
import json
import os
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

import export_json as ex

E = ex.charger("csv" if "csv" in sys.argv else "xml")
ICI = os.path.dirname(os.path.abspath(__file__))


def operation(q, b):
    l, c = ex.operation_olap(q["magasin"], q["ligne"], q["colonne"], q["operation"])
    return {"ligne": l, "colonne": c}


ROUTES = {
    "meta": lambda q, b: ex.meta(E),
    "olap": lambda q, b: ex.olap(E, q["magasin"], q["ligne"], q["colonne"], q["mesure"],
                                 json.loads(q.get("filtres", "{}"))),
    "operation": operation,
    "groupage": lambda q, b: ex.groupage(E, q["critere"], int(q["k"]), int(q.get("graine", 0)),
                                         q.get("normaliser") == "1", int(q.get("essais", 1))),
    "coude": lambda q, b: ex.coude(E, int(q.get("kmax", 8))),
    "arbre": lambda q, b: ex.arbre(E, int(q.get("max_prof", 3))),
    "predire": lambda q, b: ex.predire_session(E, b, int(q.get("max_prof", 3))),
    "rfm": lambda q, b: ex.rfm(E),
    "regles": lambda q, b: ex.regles_association(E, q.get("niveau", "session"),
                                                 float(q.get("support", 0.01)),
                                                 float(q.get("confiance", 0.15))),
}


class Gestionnaire(BaseHTTPRequestHandler):
    def repondre(self, code, contenu, type_="application/json; charset=utf-8"):
        donnees = contenu if isinstance(contenu, bytes) else json.dumps(contenu, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", type_)
        self.send_header("Content-Length", str(len(donnees)))
        self.end_headers()
        self.wfile.write(donnees)

    def traiter(self, corps=None):
        url = urlparse(self.path)
        if url.path == "/":
            with open(os.path.join(ICI, "index.html"), "rb") as f:
                return self.repondre(200, f.read(), "text/html; charset=utf-8")
        nom = url.path[len("/api/"):] if url.path.startswith("/api/") else ""
        if nom not in ROUTES:
            return self.repondre(404, {"erreur": "Page introuvable."})
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        try:
            self.repondre(200, ROUTES[nom](q, corps))
        except KeyError as e:
            self.repondre(400, {"erreur": "Paramètre manquant : %s" % e})
        except (ValueError, TypeError) as e:
            self.repondre(400, {"erreur": str(e)})

    def do_GET(self):
        self.traiter()

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        try:
            corps = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return self.repondre(400, {"erreur": "Corps JSON invalide."})
        self.traiter(corps)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    adresse = ("127.0.0.1", 8000)
    print("OAD prêt sur http://localhost:8000  (Ctrl+C pour arrêter)")
    webbrowser.open("http://localhost:8000")
    ThreadingHTTPServer(adresse, Gestionnaire).serve_forever()