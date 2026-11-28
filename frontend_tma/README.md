# Frontend React -- Assistant TMA

Interface web complète (chat, formulaire de renforcement, validation admin),
qui consomme l'API REST Django (`projet_tma`).

## Installation

```bash
npm install
```

## Lancer en développement

Le backend Django doit tourner en parallèle (voir `projet_tma/README.md`) :

```bash
npm run dev
```

Ouvrez ensuite **http://localhost:5173**.

## Configuration de l'URL de l'API

Par défaut, le frontend appelle `http://127.0.0.1:8000/api`. Si votre backend
tourne sur une autre adresse/port, créez un fichier `.env.local` :

```
VITE_API_BASE=http://127.0.0.1:8000/api
```

## Structure du projet

```
src/
├── api/client.js              Client HTTP vers l'API Django
├── components/
│   ├── Sidebar.jsx             Navigation + liste des conversations
│   ├── MessageBubble.jsx       Affichage d'un message (parse les sections ## du LLM)
│   └── *.css                   Styles associés
├── pages/
│   ├── ChatPage.jsx             Page principale : chat avec mémoire
│   ├── NewIncidentPage.jsx      Formulaire de renforcement du RAG
│   └── AdminValidationPage.jsx  Validation des incidents soumis
├── styles/
│   ├── tokens.css               Variables de design (couleurs, typographie)
│   └── global.css               Styles globaux et layout
└── App.jsx                      Routage (react-router-dom)
```

## Build de production

```bash
npm run build
```

Génère le dossier `dist/` (fichiers statiques prêts à déployer, ex. servis
par Nginx ou tout hébergeur statique).

## Prérequis pour un test fonctionnel complet

1. Backend Django lancé (`python manage.py runserver`)
2. Ollama lancé avec `nomic-embed-text` et `llama3:8b` installés
3. La base ChromaDB déjà indexée (`03_embed_index.py` déjà exécuté au moins une fois)
