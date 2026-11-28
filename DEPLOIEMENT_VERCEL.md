# Déploiement sur Vercel

Architecture :

```
Vercel projet 1 : frontend_tma (React/Vite)  ──►  Vercel projet 2 : Django (API)
                                                     ├──► Neon PostgreSQL + pgvector
                                                     ├──► Groq   (génération)
                                                     └──► Gemini (embeddings)
```

## 1. Base Neon (une fois)
1. Créer un compte sur https://neon.tech, puis un projet.
2. Copier la chaîne de connexion (bouton **Connect**) : `postgresql://...?sslmode=require`.
3. La mettre dans `rag_pipeline_updates/.env` sous `DATABASE_URL=...`.

## 2. Préparer la base depuis votre PC
```powershell
cd projet_tma
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate            # crée les tables Django dans Neon
python manage.py createsuperuser    # compte admin
cd ..\rag_pipeline_updates
python 02_chunk.py                  # si data/chunks.json n'existe pas encore
python 03_embed_index.py            # remplit la table tma_chunks (pgvector)
python 04_test_search.py            # vérifie la recherche
```

(Facultatif) Récupérer les données de l'ancien SQLite : AVANT d'ajouter DATABASE_URL,
lancer `python manage.py dumpdata --exclude contenttypes --exclude auth.permission -o data.json`,
puis APRÈS l'ajout et le migrate : `python manage.py loaddata data.json`.

## 3. Pousser sur GitHub
Le `.gitignore` fourni exclut déjà les `.env`, venv, SQLite et chroma_db.

## 4. Projet Vercel n°1 : backend Django
- Add New > Project > importer le dépôt.
- **Root Directory : la racine du dépôt** (là où se trouvent `vercel.json` et `requirements.txt`).
- Environment Variables :
  | Nom | Valeur |
  |---|---|
  | DATABASE_URL | chaîne Neon |
  | GROQ_API_KEY | gsk_... |
  | GEMINI_API_KEY | clé Gemini |
  | LLM_MODEL | openai/gpt-oss-120b |
  | DJANGO_SECRET_KEY | `python -c "import secrets; print(secrets.token_urlsafe(50))"` |
  | DJANGO_DEBUG | False |
  | FRONTEND_URL | (à remplir après l'étape 5, ex. https://tma-frontend.vercel.app) |
- Deploy. Tester : `https://<backend>.vercel.app/admin/`.

## 5. Projet Vercel n°2 : frontend
- Add New > Project > même dépôt.
- **Root Directory : `frontend_tma`** (framework détecté : Vite).
- Environment Variable : `VITE_API_BASE` = `https://<backend>.vercel.app/api`
- Deploy.

## 6. Relier les deux
Dans le projet backend : `FRONTEND_URL` = URL du frontend, puis **Redeploy**.

## Recalibrer les seuils (important)
Les seuils de `views_api.py` avaient été calibrés pour Ollama. Avec Gemini,
regardez les lignes `[DEBUG]` (Vercel > Logs) et ajustez si besoin, sans
toucher au code, via les variables : `SEUIL_HORS_PERIMETRE`,
`SEUIL_CONFIANCE_ELEVEE`, `SEUIL_NOUVEAU_SUJET`.
