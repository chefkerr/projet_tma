# Assistant TMA — documentation générale

Assistant de support technique (TMA) qui recherche des incidents connus dans une base documentaire, puis propose un diagnostic. Le dépôt contient une interface React, une API Django REST et un pipeline RAG (recherche augmentée par documents).

> **État de la configuration IA :** le pipeline appelle actuellement Ollama en local. Le passage à un fournisseur LLM distant avec clé API n’est pas encore configuré ici. Ce README décrit les composants concernés et les précautions à prendre pour préparer cette migration. La recherche vectorielle et la génération d’embeddings utilisent aussi Ollama aujourd’hui : migrer la génération seule ne les remplace pas.

## Composants

| Dossier | Rôle |
|---|---|
| `frontend_tma/` | Interface React/Vite : chat, soumission d’incidents et pages de validation. |
| `projet_tma/` | API Django REST, authentification utilisateur, conversations et orchestration des diagnostics. |
| `rag_pipeline_updates/` | Extraction/nettoyage des documents, découpage, indexation ChromaDB, recherche et génération de diagnostic. |

Flux général : navigateur → API Django → recherche dans ChromaDB → génération du diagnostic → sauvegarde de la conversation et réponse au navigateur.

## Prérequis

- Python 3.10 ou version compatible avec les dépendances du projet
- Node.js et npm
- Ollama pour la configuration actuelle (embeddings et génération)
- Les documents source des incidents à indexer

## Installation et lancement local

Ouvrir deux terminaux à la racine du dépôt.

### 1. Backend Django

```powershell
cd projet_tma
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:RAG_PIPELINE_DIR = "..\rag_pipeline_updates"
python manage.py migrate
python manage.py runserver
```

L’API démarre sur `http://127.0.0.1:8000`. Le réglage `RAG_PIPELINE_DIR` indique à Django où importer le pipeline RAG.

### 2. Modèles locaux (configuration actuelle)

Installer et démarrer Ollama, puis récupérer les modèles configurés :

```powershell
ollama serve
ollama pull nomic-embed-text
ollama pull llama3.2:1b
```

Le modèle de génération peut être choisi avec `LLM_MODEL` (par défaut `llama3.2:1b`). L’index ChromaDB doit également avoir été créé avant la recherche ; voir la section Pipeline RAG.

### 3. Frontend React

```powershell
cd frontend_tma
npm install
npm run dev
```

Vite affiche l’adresse locale, généralement `http://localhost:5173`. L’URL de l’API peut être réglée dans `frontend_tma/.env.local` :

```env
VITE_API_BASE=http://127.0.0.1:8000/api
```

## Pipeline RAG

Les scripts de `rag_pipeline_updates/` représentent les étapes de préparation des données :

1. `01_extract_clean.py` : extraction et nettoyage des sources.
2. `02_chunk.py` : découpage des textes en segments.
3. `03_embed_index.py` : calcul des embeddings et indexation dans ChromaDB.
4. `04_test_search.py` : vérification de la recherche.
5. `05_generate_diagnostic.py` : génération d’un diagnostic depuis la ligne de commande.

Exécuter les scripts depuis le dossier du pipeline, dans l’ordre adapté aux données fournies. Les chemins d’entrée doivent pointer vers les documents réels du projet. Les scripts d’embeddings actuels contactent Ollama sur `localhost:11434` et utilisent `nomic-embed-text`.

## Préparer l’utilisation d’un fournisseur LLM avec API key

La clé d’un fournisseur LLM est un secret serveur. Elle doit être lue uniquement par le backend/pipeline Python. **Ne la mettez jamais dans le code, dans Git, dans une capture d’écran, ni dans une variable `VITE_*`** : les variables Vite sont intégrées au code livré au navigateur.

Choisissez le fournisseur et son modèle, puis définissez la clé dans l’environnement du terminal qui lance Django. Utilisez le nom de variable documenté par le fournisseur (exemple générique ci-dessous) :

```powershell
$env:LLM_API_KEY = "votre_cle"
```

Pour que cette configuration fonctionne, le code de génération doit ensuite être adapté pour :

- lire la clé avec `os.environ` côté Python et retourner une erreur claire si elle manque ;
- envoyer les requêtes au point d’accès et au format attendus par le fournisseur ;
- sélectionner un modèle pris en charge et gérer les erreurs réseau/limites de requêtes ;
- retirer les contrôles propres à Ollama (`check_llm_available`) du parcours de génération distante ;
- conserver l’interface de la fonction de génération autant que possible, afin que Django continue d’appeler le pipeline de la même façon.

Le module de génération principal se trouve dans `rag_pipeline_updates/generate_diagnostic.py`. L’API Django l’importe depuis `diagnostics/views_api.py`. Certaines fonctionnalités, comme le contrôle de pertinence et la classification, réutilisent également cette fonction : elles doivent être vérifiées avec le nouveau fournisseur.

Les embeddings sont un réglage indépendant. `03_embed_index.py` et `04_test_search.py` utilisent Ollama pour créer les vecteurs de recherche. Pour les remplacer aussi par une API distante, il faudra choisir un modèle d’embeddings compatible et réindexer les documents avec ce même modèle. Ne mélangez pas des vecteurs produits par des modèles différents dans la même collection ChromaDB.

### Gérer la clé localement

Pour éviter de saisir la clé à chaque ouverture de terminal, un fichier `.env` local peut être utilisé si le projet ajoute un chargeur comme `python-dotenv` et charge le fichier au démarrage. Exemple de contenu local :

```env
LLM_API_KEY=votre_cle
LLM_MODEL=nom-du-modele
```

Ajoutez `.env` à `.gitignore` et ne commitez jamais ce fichier. Vous pouvez commiter un `.env.example` ne contenant que des valeurs fictives. En production, configurez le secret dans le gestionnaire de secrets ou les variables d’environnement de l’hébergeur.

Si une clé a déjà été publiée ou partagée, révoquez-la auprès du fournisseur et créez-en une nouvelle.

## Authentification de l’application et clé du fournisseur IA

Ces deux identifiants ne sont pas interchangeables :

- **Clé API du fournisseur LLM** : utilisée par le serveur Python pour appeler le modèle distant ; elle reste privée côté serveur.
- **Token utilisateur Django** : utilisé par le frontend pour authentifier un utilisateur auprès de l’API du projet. Il est créé après connexion et envoyé dans les requêtes à l’API Django.

Le frontend ne doit jamais recevoir la clé du fournisseur LLM. La migration de l’appel au modèle n’implique pas, à elle seule, de changer le mécanisme de connexion des utilisateurs.

## Routes et configuration utiles

- Interface de développement : `http://localhost:5173`
- API Django : `http://127.0.0.1:8000/api`
- Administration Django : `http://127.0.0.1:8000/admin/`
- Réglages backend : `projet_tma/tma_config/settings.py`
- Client frontend : `frontend_tma/src/api/client.js`

Les routes détaillées sont définies dans `projet_tma/diagnostics/` et `projet_tma/tma_config/urls.py`.

## Dépannage rapide

- **Django ne trouve pas le pipeline** : vérifier `RAG_PIPELINE_DIR` et le chemin vers `rag_pipeline_updates`.
- **Ollama ne répond pas** : vérifier que le service tourne et que le modèle demandé est installé.
- **Aucun résultat de recherche** : vérifier que les sources ont été traitées et que l’index ChromaDB existe au chemin attendu.
- **Le frontend ne joint pas l’API** : vérifier que Django tourne et que `VITE_API_BASE` correspond à son adresse.
- **Erreur d’authentification** : se connecter via l’API du projet et vérifier que le frontend utilise le token utilisateur Django.
- **Après migration vers une API distante** : vérifier la variable secrète côté backend, le nom du modèle, la configuration réseau et les erreurs renvoyées par le fournisseur.

## Sécurité et données

- Ne pas commiter de clés, mots de passe ou tokens.
- Ne pas exposer de clé LLM dans React ou dans une réponse de l’API.
- Remplacer les valeurs de développement avant tout déploiement accessible à d’autres personnes.
- Vérifier les règles de partage des données avant d’envoyer des descriptions d’incidents à un service distant.
