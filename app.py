"""Gestion des étudiants — mini-projet Cloud Computing.

Application Flask + SQLite, prête à être déployée sur Render.
Fonctions obligatoires : ajouter, lister, modifier, supprimer, statistiques.
Fonctions facultatives : recherche / filtrage, export CSV, interface responsive.
"""
import csv
import io
import os
import re
import sqlite3

from flask import (
    Flask, Response, flash, g, redirect, render_template, request, url_for,
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.environ.get("DATABASE_PATH", os.path.join(BASE_DIR, "students.db"))

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-only-change-me")

NIVEAUX = ["1ère année", "2ème année", "3ème année", "Master 1", "Master 2"]
FILIERES_SUGGEREES = [
    "Informatique", "Génie électrique", "Génie mécanique",
    "Génie civil", "Gestion", "Multimédia",
]
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# Données fictives uniquement (aucune donnée personnelle réelle).
DEMO = [
    ("ET001", "Ben Salah", "Yassine", "yassine.bensalah@exemple.tn", "Informatique", "2ème année"),
    ("ET002", "Trabelsi", "Meriem", "meriem.trabelsi@exemple.tn", "Informatique", "3ème année"),
    ("ET003", "Gharbi", "Ahmed", "ahmed.gharbi@exemple.tn", "Génie électrique", "1ère année"),
    ("ET004", "Jlassi", "Salma", "salma.jlassi@exemple.tn", "Multimédia", "2ème année"),
    ("ET005", "Mansouri", "Omar", "omar.mansouri@exemple.tn", "Gestion", "Master 1"),
    ("ET006", "Chaabane", "Nour", "nour.chaabane@exemple.tn", "Informatique", "Master 2"),
    ("ET007", "Hamdi", "Rania", "rania.hamdi@exemple.tn", "Génie civil", "3ème année"),
    ("ET008", "Khemiri", "Walid", "walid.khemiri@exemple.tn", "Génie mécanique", "1ère année"),
    ("ET009", "Bouzid", "Ines", "ines.bouzid@exemple.tn", "Multimédia", "1ère année"),
    ("ET010", "Dridi", "Sami", "sami.dridi@exemple.tn", "Informatique", "1ère année"),
]


# ---------------------------------------------------------------- base de données
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = sqlite3.connect(DATABASE)
    db.execute(
        """CREATE TABLE IF NOT EXISTS etudiants (
               numero  TEXT PRIMARY KEY,
               nom     TEXT NOT NULL,
               prenom  TEXT NOT NULL,
               email   TEXT NOT NULL,
               filiere TEXT NOT NULL,
               niveau  TEXT NOT NULL
           )"""
    )
    db.commit()
    db.close()


init_db()  # exécuté aussi sous gunicorn (import du module)


# ---------------------------------------------------------------- validation
def lire_formulaire(form):
    data = {k: form.get(k, "").strip() for k in
            ("numero", "nom", "prenom", "email", "filiere", "niveau")}
    erreurs = []
    if not data["numero"]:
        erreurs.append("Le numéro est obligatoire.")
    if not data["nom"]:
        erreurs.append("Le nom est obligatoire.")
    if not data["prenom"]:
        erreurs.append("Le prénom est obligatoire.")
    if not EMAIL_RE.match(data["email"]):
        erreurs.append("L'adresse email n'est pas valide (exemple : nom@exemple.tn).")
    if not data["filiere"]:
        erreurs.append("La filière est obligatoire.")
    if data["niveau"] not in NIVEAUX:
        erreurs.append("Choisissez un niveau d'études dans la liste.")
    return data, erreurs


# ---------------------------------------------------------------- pages
@app.route("/")
def index():
    q = request.args.get("q", "").strip()
    filiere = request.args.get("filiere", "").strip()
    niveau = request.args.get("niveau", "").strip()

    sql = "SELECT * FROM etudiants WHERE 1=1"
    params = []
    if q:
        sql += " AND (numero LIKE ? OR nom LIKE ? OR prenom LIKE ? OR email LIKE ?)"
        params += [f"%{q}%"] * 4
    if filiere:
        sql += " AND filiere = ?"
        params.append(filiere)
    if niveau:
        sql += " AND niveau = ?"
        params.append(niveau)
    sql += " ORDER BY nom COLLATE NOCASE, prenom COLLATE NOCASE"

    db = get_db()
    etudiants = db.execute(sql, params).fetchall()
    filieres = [r["filiere"] for r in
                db.execute("SELECT DISTINCT filiere FROM etudiants ORDER BY filiere")]
    total = db.execute("SELECT COUNT(*) FROM etudiants").fetchone()[0]
    return render_template(
        "index.html", etudiants=etudiants, filieres=filieres, niveaux=NIVEAUX,
        q=q, filiere=filiere, niveau=niveau, total=total,
        filtre_actif=bool(q or filiere or niveau),
    )


@app.route("/ajouter", methods=["GET", "POST"])
def ajouter():
    data = {k: "" for k in ("numero", "nom", "prenom", "email", "filiere", "niveau")}
    if request.method == "POST":
        data, erreurs = lire_formulaire(request.form)
        if not erreurs:
            db = get_db()
            if db.execute("SELECT 1 FROM etudiants WHERE numero = ?",
                          (data["numero"],)).fetchone():
                erreurs.append(f"Le numéro {data['numero']} existe déjà : il doit être unique.")
            else:
                db.execute(
                    "INSERT INTO etudiants VALUES (:numero,:nom,:prenom,:email,:filiere,:niveau)",
                    data,
                )
                db.commit()
                flash(f"{data['prenom']} {data['nom']} a été ajouté.", "ok")
                return redirect(url_for("index"))
        for e in erreurs:
            flash(e, "erreur")
    return render_template("form.html", e=data, edition=False,
                           niveaux=NIVEAUX, filieres=FILIERES_SUGGEREES)


@app.route("/modifier/<numero>", methods=["GET", "POST"])
def modifier(numero):
    db = get_db()
    etudiant = db.execute("SELECT * FROM etudiants WHERE numero = ?", (numero,)).fetchone()
    if etudiant is None:
        flash("Cet étudiant n'existe pas.", "erreur")
        return redirect(url_for("index"))
    data = dict(etudiant)
    if request.method == "POST":
        data, erreurs = lire_formulaire(request.form)
        data["numero"] = numero  # le numéro ne change pas
        erreurs = [x for x in erreurs if "numéro" not in x]
        if not erreurs:
            db.execute(
                """UPDATE etudiants SET nom=:nom, prenom=:prenom, email=:email,
                   filiere=:filiere, niveau=:niveau WHERE numero=:numero""",
                data,
            )
            db.commit()
            flash(f"Les informations de {data['prenom']} {data['nom']} ont été mises à jour.", "ok")
            return redirect(url_for("index"))
        for e in erreurs:
            flash(e, "erreur")
    return render_template("form.html", e=data, edition=True,
                           niveaux=NIVEAUX, filieres=FILIERES_SUGGEREES)


@app.route("/supprimer/<numero>", methods=["POST"])
def supprimer(numero):
    db = get_db()
    db.execute("DELETE FROM etudiants WHERE numero = ?", (numero,))
    db.commit()
    flash(f"L'étudiant {numero} a été supprimé.", "ok")
    return redirect(url_for("index"))


@app.route("/statistiques")
def statistiques():
    db = get_db()
    total = db.execute("SELECT COUNT(*) FROM etudiants").fetchone()[0]
    par_filiere = [dict(r) for r in db.execute(
        "SELECT filiere AS label, COUNT(*) AS n FROM etudiants "
        "GROUP BY filiere ORDER BY n DESC, filiere")]
    comptes = {r["niveau"]: r["n"] for r in db.execute(
        "SELECT niveau, COUNT(*) AS n FROM etudiants GROUP BY niveau")}
    par_niveau = [{"label": n, "n": comptes.get(n, 0)} for n in NIVEAUX]
    return render_template("stats.html", total=total,
                           par_filiere=par_filiere, par_niveau=par_niveau)


@app.route("/export.csv")
def export_csv():
    rows = get_db().execute(
        "SELECT numero, nom, prenom, email, filiere, niveau FROM etudiants ORDER BY numero"
    ).fetchall()
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["numero", "nom", "prenom", "email", "filiere", "niveau"])
    w.writerows([tuple(r) for r in rows])
    # BOM UTF-8 pour que Excel affiche correctement les accents
    return Response("\ufeff" + out.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=etudiants.csv"})


@app.route("/demo", methods=["POST"])
def demo():
    db = get_db()
    db.executemany("INSERT OR IGNORE INTO etudiants VALUES (?,?,?,?,?,?)", DEMO)
    db.commit()
    flash("Données fictives chargées.", "ok")
    return redirect(url_for("index"))


@app.route("/health")
def health():
    return {"status": "ok"}


if __name__ == "__main__":
    app.run(debug=True, port=int(os.environ.get("PORT", 5000)))
