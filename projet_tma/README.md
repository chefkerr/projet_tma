# Interface web -- Assistant TMA (BF7, Sprint 2, J24-J26)

Ce projet Django est l'interface utilisateur de l'assistant TMA. Il ne contient
**aucune logique métier propre** : il appelle directement les modules déjà
écrits et testés dans le dossier `rag_pipeline/` (recherche sémantique,
construction du prompt, génération LLM, traçabilité).

## Organisation des dossiers attendue

Ce projet doit être placé **au même niveau** (dossier frère) que `rag_pipeline/` :

```
src/
├── rag_pipeline/          <-- votre projet existant (déjà fonctionnel)
│   ├── search_engine.py
│   ├── prompt_builder.py
│   ├── generate_diagnostic.py
│   ├── traceability.py
│   ├── 05_generate_diagnostic.py
│   ├── chroma_db/
│   ├── historique.sqlite3
│   └── ...
└── projet_tma/            <-- ce projet Django
    ├── manage.py
    ├── tma_config/
    ├── diagnostics/
    ├── templates/
    └── static/
```

Si votre organisation est différente, définissez la variable d'environnement
`RAG_PIPELINE_DIR` avant de lancer Django (voir plus bas), au lieu de modifier
`settings.py`.

## 1. Installation

Utilisez de préférence le **même venv** que votre projet `rag_pipeline`
(il contient déjà `requests`, `chromadb`, etc. dont ce projet a besoin
indirectement) :

```powershell
cd chemin\vers\projet_tma
..\rag_pipeline\venv\Scripts\activate   # réutilise le venv existant
pip install -r requirements.txt
```

## 2. Vérifier le chemin vers rag_pipeline

Par défaut, `tma_config/settings.py` suppose que `rag_pipeline/` est un
dossier frère de `projet_tma/`. Si ce n'est pas le cas, définissez :

```powershell
$env:RAG_PIPELINE_DIR = "D:\chemin\complet\vers\rag_pipeline"
```

avant de lancer les commandes ci-dessous (dans le même terminal PowerShell).

## 3. Lancer le serveur

```powershell
python manage.py migrate
python manage.py runserver
```

Ouvrez ensuite **http://127.0.0.1:8000/** dans votre navigateur.

## 4. Prérequis pour que le diagnostic fonctionne

Comme pour `05_generate_diagnostic.py` en ligne de commande, il faut qu'Ollama
tourne en arrière-plan avec les deux modèles installés :

```powershell
ollama serve
ollama pull nomic-embed-text
ollama pull llama3:8b
```

## Pages disponibles

| URL | Rôle |
|---|---|
| `/` | Formulaire de soumission d'un incident + affichage du diagnostic généré |
| `/historique/` | Liste des analyses précédentes (traçabilité BF8) |
| `/admin/` | Interface d'administration Django (non configurée pour l'instant) |

## Ce que fait exactement `diagnostics/views.py`

Il importe et appelle directement les fonctions de `rag_pipeline/` :
- `search_incidents()` (recherche sémantique)
- `build_prompt()` (construction du prompt)
- `generate_diagnostic()` (appel LLM)
- `log_analysis()` / `get_history()` (traçabilité)

via la fonction d'orchestration `diagnose()` de `05_generate_diagnostic.py`,
exactement comme le script en ligne de commande déjà testé.

## Prochaine étape (Sprint 2, J27-J30)

- J27 : vérifier que la navigation entre les pages est fluide (déjà fonctionnel)
- J28 : tests de bout en bout sur les 3 domaines (web, infra, base de données),
  comme déjà fait en ligne de commande
- J29 : optimisation (garder le modèle LLM "chaud" pour éviter les longs
  temps de réponse après inactivité)
- J30 : revue finale et documentation
