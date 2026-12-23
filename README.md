<p align="center"><img src="assets/logo_full.png" alt="MaintiDoc" width="320"></p>

# MaintiDoc

Assistant documentaire multimodal et agentique pour la maintenance. Il répond à partir des manuels PDF, cite la page utilisée, consulte l'historique des pannes et prépare un ticket qu'un humain doit valider.

Projet intégrateur d'IA générative (PFA), EMSI, 5e année IA et Data. Auteur : Anass Hameddine.

> MaintiDoc est une aide documentaire. Il ne pilote aucun équipement et ne remplace ni les procédures de sécurité ni un technicien habilité. Les équipements, utilisateurs et tickets sont fictifs.

## Ce que fait l'application

- Répond en français ou en anglais, avec le document et la page comme source.
- Demande une précision quand un code existe sur les deux équipements (AL-01, par exemple).
- Refuse de répondre quand l'information n'est pas dans la documentation.
- Accepte une photo, pour retrouver la figure la plus proche dans les manuels.
- Consulte l'historique et les tickets ouverts par des outils MCP.
- Crée un ticket seulement après validation humaine, sans doublon.
- Limite les documents selon le rôle : technicien ou responsable.
- Fonctionne sur le web (avec dictée vocale), Telegram (texte et voix) et Discord (texte).

## Architecture

![Architecture générale : interfaces, sécurité, superviseur et agents, données et modèles](docs/images/00_architecture.png)

Le même schéma, en détail :

```mermaid
flowchart TD
    U["Technicien ou responsable"] --> I["Web Gradio, Telegram, Discord"]
    I --> A["Connexion et rôle"]
    A --> G["Garde : détection d'injection"]
    G --> S{"Superviseur LangGraph"}
    S -->|"équipement ambigu"| C["Clarification"]
    S --> D["Agent Documentation"]
    S --> M["Agent Maintenance"]
    S --> V["Validation humaine"]
    D --> R["Recherche, reranker, fusion RRF"]
    R --> Q[("Qdrant : texte et images")]
    D --> L["Qwen2.5 3B via Ollama"]
    D --> K["Vérification des citations"]
    M --> P["Serveur MCP"]
    V -->|"ticket approuvé, jeton signé"| P
    P --> B[("SQLite : historique, tickets, audit")]
    S --> F["Réponse sourcée"]
```

**Le parcours d'une question**

![Les 8 étapes entre la question et la réponse avec sa source](docs/images/09_parcours_question.png)

| Brique | Choix |
|---|---|
| Extraction | PyMuPDF, RapidOCR, Qwen2.5-VL 3B pour décrire les figures à l'indexation |
| Embeddings | bge-m3 (texte), CLIP ViT-B/32 (images) |
| Base vectorielle | Qdrant |
| Reranker | mMiniLMv2-L12 multilingue, adapté aux manuels |
| Génération | Qwen2.5 3B, en local avec Ollama |
| Orchestration | LangGraph : un superviseur et deux agents |
| Outils | Serveur MCP, base SQLite |
| Sécurité | argon2, rôles, jeton HMAC, détection d'injection, journal |
| Déploiement | Docker Compose, MLflow, page de surveillance |

## Résultats

**Recherche** (76 questions : 25 officielles et 51 ajoutées)

| Mesure | Recherche seule | Avec reranker adapté et fusion |
|---|---|---|
| Recall@5 | 0,947 | **0,980** |
| nDCG@5 | 0,823 | **0,880** |
| MRR@10 | 0,796 | **0,856** |

**Réponses** (27 questions officielles)

| Mesure | Avant corrections | Après |
|---|---|---|
| Comportement attendu (répondre, demander, refuser) | 0,96 | **1,00** |
| Exactitude, notée à la main | 0,72 | **0,76** |

Précision des citations : 0,73. Rappel des citations : 0,79. Temps moyen : 2,5 s par question sur le PC de test (RTX 2050 4 Go, 16 Go de RAM).

**Tests de bout en bout dans Docker :** 12/12 scénarios et 24/24 vérifications de sécurité.

**Lecture honnête de ces chiffres**
- Avec le reranker d'origine et la même fusion, le Recall@5 est de 0,967. L'écart avec la version adaptée (0,980) est trop faible, sur 76 questions, pour prouver l'intérêt de l'entraînement seul.
- Le passage de 0,72 à 0,76 en exactitude ne porte que sur 27 questions : ce n'est pas une preuve statistique.
- Les notes d'exactitude ont été proposées par Claude, puis soumises à la relecture de l'auteur.

## Installation

Il faut Windows, [uv](https://docs.astral.sh/uv/), [Ollama](https://ollama.com) et Docker Desktop.

**1. Récupérer le projet et les modèles**

```powershell
git clone https://github.com/anasshameddine/MAINTIDOC.git
cd MAINTIDOC
uv sync
ollama pull qwen2.5:3b
ollama pull qwen2.5vl:3b
ollama pull bge-m3
Copy-Item .env.example .env
```

**2. Construire l'index** (une seule fois)

```powershell
uv run python -m maintidoc_anass.ingestion.extract_figures data/raw/Manuel_Maintenance_SAN_Projet_Integrateur.pdf data/processed/san
uv run python -m maintidoc_anass.ingestion.extract_figures data/raw/Manuel_Maintenance_UPS_Projet_Integrateur.pdf data/processed/ups
uv run python -m maintidoc_anass.ingestion.ocr_all
uv run python -m maintidoc_anass.ingestion.describe_all
uv run python -m maintidoc_anass.ingestion.index_text
uv run python -m maintidoc_anass.ingestion.index_images
uv run python -m maintidoc_anass.ingestion.restricted_doc
uv run python -m maintidoc_anass.mcp_server.seed
```

**3. Créer les utilisateurs** (le mot de passe est demandé, 10 caractères au minimum)

```powershell
uv run python -m maintidoc_anass.security.users create anass --role responsable
uv run python -m maintidoc_anass.security.users create marc --role technicien
```

**4. Entraîner le reranker** (facultatif : sans lui, l'application utilise le modèle d'origine)

```powershell
uv run python -m maintidoc_anass.training.make_pairs --qwen
uv run python -m maintidoc_anass.training.train_reranker
```

**5. Lancer**

```powershell
docker compose up -d --build
```

| Page | Adresse |
|---|---|
| Application | http://localhost:7860 |
| Surveillance (responsable) | http://localhost:7860/md-monitoring |
| Qdrant | http://localhost:6333/dashboard |
| MLflow | http://localhost:5000 |

Arrêter : `docker compose down`. Sans Docker : `uv run python -m maintidoc_anass.run_all`.

Les bots Telegram et Discord sont facultatifs. Ils démarrent si `TELEGRAM_BOT_TOKEN`, `TELEGRAM_OWNER_ID`, `DISCORD_BOT_TOKEN` et `DISCORD_OWNER_ID` sont dans `.env`.

## Tests et évaluation

```powershell
docker compose exec app python -m maintidoc_anass.evaluation.scenarios
docker compose exec app python -m maintidoc_anass.evaluation.security_scenarios
uv run python -m maintidoc_anass.evaluation.retrieval_metrics
uv run python -m maintidoc_anass.evaluation.answer_metrics
```

Envoyer les résultats dans MLflow, Compose allumé :

```powershell
uv run --no-project --with mlflow-skinny==3.19.0 python src/maintidoc_anass/deployment/log_mlflow.py
```

## Organisation du code

| Dossier de `src/maintidoc_anass` | Rôle |
|---|---|
| `core` | Schéma des données, accès, modèles, base vectorielle, mesures |
| `ingestion` | PDF vers texte, tableaux, figures, puis index |
| `retrieval` | Recherche texte et image, fusion, reranker |
| `orchestration` | Superviseur, agents et graphe LangGraph |
| `mcp_server` | Outils MCP, jeton d'approbation, base des tickets |
| `security` | Utilisateurs, rôles, injection, journal |
| `interface` | Web, Telegram, Discord, voix, surveillance |
| `evaluation` | Jeux de test, mesures, scénarios |
| `training` | Exemples et entraînement du reranker |
| `deployment` | Copie de l'index vers Qdrant, envoi vers MLflow |

## Bilan

![Ce qui a marché, ce qui marche en partie, ce qui n'a pas marché](docs/images/08_bilan.png)

## Limites et écarts avec le cahier des charges

| Prévu | Réalisé | Pourquoi ou suite possible |
|---|---|---|
| 30 à 50 documents | 2 manuels et 1 document réservé | Ajouter d'autres manuels |
| Modèle vision 7B qui lit la photo de l'utilisateur | Modèle 3B, utilisé seulement à l'indexation | Carte graphique de 4 Go. La photo sert à retrouver une figure, elle n'est pas interprétée |
| 150 scénarios | 78 questions, 12 scénarios, 24 vérifications de sécurité | Étendre le jeu de test |
| 800 à 1 500 exemples d'entraînement | 431 pour la version retenue | Corpus trop petit |
| 90 % de citations correctes | 73 % de précision | Modèle de génération plus grand |
| FastAPI et Streamlit | Gradio | Une interface et un serveur en un seul programme |
| PostgreSQL et MinIO | SQLite et fichiers locaux | Suffisant pour un prototype |
| Prompts versionnés en YAML, tests unitaires, CI | Prompts dans le code, scénarios lancés à la main | À faire |

Autres limites connues :
- Trois réponses officielles sur 27 sont fausses (SAN-Q02, SAN-Q11, SAN-Q12) et sept sont incomplètes.
- Deux questions d'urgence du jeu étendu sont refusées à tort, dont une coupure de courant.
- L'appel vocal avec avatar existe, mais il est en pause : trop lent et trop sensible au bruit.
- Ollama tourne sur Windows, hors de Docker. La surveillance n'envoie pas d'alertes.

## Fiches de révision

- [Ticket 1 : du PDF à l'index](docs/images/01_ticket1_index.png)
- [Ticket 2 : trouver le bon passage](docs/images/02_ticket2_recherche.png)
- [Ticket 3 : un superviseur et deux agents](docs/images/03_ticket3_agents.png)
- [Ticket 4 : des tickets validés par un humain](docs/images/04_ticket4_mcp.png)
- [Ticket 5 : sécurité](docs/images/05_ticket5_securite.png)
- [Ticket 6 : mesurer et améliorer](docs/images/06_ticket6_evaluation.png)
- [Ticket 7 : déployer et surveiller](docs/images/07_ticket7_deploiement.png)
- [Les mesures expliquées](docs/images/10_fiche_mesures.png)

## Usage de l'IA

Le projet a été construit avec l'aide de Claude. Le rôle de chacun, les erreurs corrigées, les indicateurs et le coût estimé sont dans [LLMOGRAPHIE.md](LLMOGRAPHIE.md).
