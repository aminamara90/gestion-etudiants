# Gestion des étudiants — Mini-projet Cloud Computing

Application web Flask + SQLite : ajout, liste, modification, suppression, statistiques,
recherche/filtrage et export CSV.

## Lancer en local
```bash
python -m venv venv
# Windows : venv\Scripts\activate      |  macOS/Linux : source venv/bin/activate
pip install -r requirements.txt
python app.py
```
Puis ouvrir http://127.0.0.1:5000

## Déploiement Render
- Build Command : `pip install -r requirements.txt`
- Start Command : `gunicorn app:app`

Les données sont stockées dans un fichier SQLite. Sur l'offre gratuite de Render,
le disque est éphémère : les données sont perdues à chaque redéploiement/redémarrage.
