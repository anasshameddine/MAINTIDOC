# LLMographie du projet MaintiDoc

Ce document décrit comment l'IA a été utilisée dans le projet : qui a décidé, qui a produit, ce qui a été vérifié et ce qui a échoué. Il suit la structure proposée par Mohammed Bousmah dans *LLMography: Transforming Human-AI Conversations into Traceability, Oversight, and Auditability Indicators* (arXiv:2606.29437, juin 2026).

## 1. Vue d'ensemble

| Élément | Valeur |
|---|---|
| Projet | MaintiDoc, assistant de maintenance multimodal et agentique |
| Auteur | Anass Hameddine, EMSI, 5e année IA et Data |
| Période | Du 19 au 23 décembre 2026, reprise de zéro |
| Durée active | Environ 16 h (estimée avec les heures des fichiers et des commits) |
| IA principale | Claude (Anthropic) : Opus pour l'architecture et les parties difficiles, Sonnet pour les tâches courantes, Haiku pour les plus simples |
| Autres IA | ChatGPT pour comprendre les concepts, un générateur d'images pour le logo, Qwen2.5 3B pour des brouillons de questions d'entraînement |
| IA dans l'application | Qwen2.5 3B, Qwen2.5-VL 3B, bge-m3, CLIP, reranker mMiniLM, Whisper |
| Traces | 15 commits Git, sorties de terminal collées dans la conversation, fichiers `data/eval_*` et `data/essais` |

## 2. Résumé de l'interaction

Type de conversation : développement guidé, par tickets. La méthode a été fixée par Anass : une mini-tâche à la fois, le modèle Claude recommandé pour chacune, des fichiers complets, l'exécution sur son PC, puis une correction à partir de ses vraies sorties.

Anass a adapté la longueur de ses prompts à l'enjeu, avec un objectif : le meilleur résultat au moindre coût.
- **Prompts détaillés quand la tâche l'exigeait :** le cadrage de départ et la refonte complète de l'interface. Ce dernier fait environ 1 700 mots, en 9 sections : audit de l'existant, défauts à éviter, exigences par écran, contraintes techniques, livrable attendu.
- **Prompts courts pour avancer :** la méthode étant déjà fixée, « go 7.2 » suffisait, avec les vraies sorties du terminal comme contexte.

Les choix techniques de base (Qdrant, fusion RRF, HMAC, argon2) viennent du cahier des charges du professeur et de la feuille de route en 7 tickets.

| Ticket | Demande et décisions d'Anass | Apport de Claude | Vérification |
|---|---|---|---|
| 1. Index | Repartir de zéro, garder deux manuels (SAN et UPS) | Extraction, schéma, index texte et image | Index contrôlé, 118 passages et 10 figures |
| 2. Recherche | Avancer par mini-tâches | OCR, reranker, fusion, droits d'accès | Comparaison des variantes |
| 3. Agents | Trois agents, dont un superviseur, et une option d'escalade | Graphe LangGraph, clarification | Scénarios de bout en bout |
| 4. MCP | Validation humaine, demandée par le sujet | Serveur MCP, jeton signé, audit | Tests de rejet et de doublon |
| 5. Sécurité | Rôles technicien et responsable | Connexion, rôles, injection, journal | 24/24 vérifications |
| 6. Évaluation | A refusé de s'arrêter aux premières limites et demandé de les améliorer | Jeux de test, entraînement, corrections | Mesures avant et après |
| 7. Déploiement | Lancer et tester chaque étape sur son PC | Docker, Compose, MLflow, surveillance | 12/12 et 24/24 dans Docker |
| Interface et bonus | Refonte de l'interface, logo, dictée, Telegram, Discord, bilingue, choix des voix | Code des interfaces | Essais réels, journaux d'appel |

## 3. Tableau des indicateurs

L'article ne publie pas de formule de calcul. Ces scores sont donc une **auto-évaluation estimée**, proposée par Claude à partir de la conversation. Ils sont à relire par l'auteur et ne prouvent rien à eux seuls. Échelle : 41 à 60 modéré, 61 à 80 bon, 81 à 100 fort.

| Indicateur | Estimation | Justification |
|---|---|---|
| Nombre de tours | Non mesuré | La plateforme ne donne pas ce total |
| Prompt Quality Score | 85/100 | Longueur adaptée à l'enjeu : prompts détaillés pour le cadrage et l'interface, courts pour les étapes déjà cadrées. Vraies sorties fournies comme contexte. Quelques échanges ont demandé une précision |
| Human Direction Score | 85/100 | Méthode, périmètre, priorités et bonus fixés par Anass |
| Human Initiative Score | 80/100 | Appel avec avatar, dictée, bots, refonte de l'interface |
| Human Oversight Score | 85/100 | Chaque étape exécutée et testée sur son PC. L'auteur déclare avoir lu environ 85 % du code, hors CSS et parties secondaires, et s'être fait expliquer les points difficiles dans un autre chat gratuit |
| AI Dependency Level | Élevé | La plus grande partie du code a été écrite par Claude |
| Auditability Score | 80/100 | Commits, sorties réelles, essais ratés conservés |
| Final Output Traceability | 80/100 | Fichiers nommés et résultats enregistrés dans MLflow |
| Privacy Risk Level | Modéré | Données du projet fictives, mais des jetons de test ont été collés dans la conversation |
| **Label recommandé** | **C : coproduction humain-IA** | Direction humaine forte, production du code surtout par l'IA |

## 4. Qui a fait quoi

| Domaine | Anass | Claude |
|---|---|---|
| Objectif, périmètre, méthode | Décide | Propose un découpage |
| Choix techniques | Applique le cahier des charges et arbitre | Compare et explique |
| Code | Installe, exécute, signale les erreurs, lit environ 85 % du code (déclaré) | Écrit la plus grande partie |
| Tests | Lance sur son PC et colle les résultats | Écrit les tests et analyse les sorties |
| Notes d'exactitude | Relecture à faire | Propose les notes |
| Interface et voix | Donne la direction, choisit le logo et les voix | Réalise |
| Bonus | Initiative | Réalise |

**Une initiative à retenir.** L'appel avec avatar est l'idée d'Anass. Claude disait d'abord que ce n'était pas faisable ; Anass a insisté et proposé de passer par le téléphone. Un prototype a ensuite fonctionné, avant d'être mis en pause pour sa lenteur et sa sensibilité au bruit.

## 5. Points forts

- Une mini-tâche à la fois, avec une exécution réelle avant de continuer.
- Mesures avant et après, sur un jeu de test séparé de l'entraînement.
- Essais ratés conservés dans `data/essais`.
- Actions sensibles protégées par du code, pas par une simple consigne au modèle.

## 6. Erreurs de l'IA et corrections

| Ce qui n'a pas marché | Comment c'est apparu | Correction |
|---|---|---|
| Deuxième entraînement du reranker, avec des questions corrigées | Pas meilleur que le premier au test | Retour à la v1, essai v2 gardé |
| Règles ajoutées au prompt (« réponds par oui ou non ») | L'exactitude est passée de 0,72 à 0,69 | Prompt simple rétabli |
| « Hors périmètre » mal interprété par le modèle | Réponse contraire au manuel | Texte reformulé en « Non, interdit » |
| Question sur une marque absente du manuel | Scénario en échec, 11/12 | Contrôle par du code, avant le modèle |
| Réponse française à une question anglaise | Remarqué par Anass | Affichage bilingue corrigé |
| L'assistant vocal s'entendait lui-même | Journaux d'appel d'Anass | Corrections, puis appel mis en pause |
| Test de scénarios impossible dans Docker | Erreur de permission sur son PC | Copie du contenu seul |

## 7. Risques

- **Dépendance :** la plus grande partie du code vient de l'IA. Pour garder la maîtrise, l'auteur a lu l'essentiel du code et demandé les explications dans un autre chat gratuit, sans consommer de crédits.
- **Évaluation :** Claude a écrit une partie des questions de test et proposé les notes, ce qui peut favoriser le système.
- **Confidentialité :** les jetons collés dans la conversation sont à régénérer avant tout usage réel.

## 8. Coût estimé

**Ce qui est mesuré.** Pour le ticket 7 et le début de cette documentation (23 décembre, 10 h 34 à 12 h 03), la plateforme indique 45 requêtes :

| Type de tokens | Quantité | Haiku | Sonnet | Opus |
|---|---|---|---|---|
| Entrée | 120 | 0,50 $ | 2 $ | 4 $ |
| Écriture en cache | 641 264 | 1 $ | 4 $ | 8 $ |
| Lecture du cache | 12 654 931 | 0,05 $ | 0,10 $ | 0,20 $ |
| Sortie | 51 845 | 2,50 $ | 10 $ | 20 $ |
| **Coût si tout était fait avec ce modèle** | **13,3 millions** | **1,40 $** | **4,35 $** | **8,70 $** |

Les prix sont par million de tokens. Pour Haiku, c'est le tarif des requêtes de plus de 100 000 tokens, car celles de ce projet en font presque 300 000 en moyenne.

Cette partie a été faite avec Opus et Sonnet : son coût est donc entre 4,35 $ et 8,70 $, soit **45 à 90 DH**.

**Ce qui est estimé.** Sur tout le projet, Haiku, Sonnet et Opus ont été utilisés, mais ni la consommation ni la part de chacun n'ont été enregistrées. En appliquant ce rythme à environ 16 h de travail :

| | Bas (80 % Sonnet, 20 % Haiku) | Haut (tout Opus) |
|---|---|---|
| Dollars | 40 $ | 95 $ |
| **Dirhams** | **environ 400 DH** | **environ 1 000 DH** |

Un second calcul, basé sur le nombre de fichiers échangés, donne 42 à 85 $ : le même ordre de grandeur.

**À bien comprendre**
- C'est la valeur au tarif de l'API, **pas la somme payée**. Avec un abonnement Claude, la dépense réelle est le prix de l'abonnement, plus les éventuels crédits supplémentaires.
- ChatGPT et le générateur d'images ne sont pas comptés.
- Les modèles de l'application tournent en local : aucun coût d'API par question.
- Hypothèses : cache d'une heure, 1 $ = 10,325 DH au 23 décembre 2026.

## 9. Limites de cette LLMographie

- Elle a été rédigée par Claude, qui est aussi l'outil évalué. L'auteur doit la relire et la corriger.
- Les premières parties de la conversation ont été reconstituées à partir de résumés, des commits et des fichiers.
- Les scores sont des estimations, pas des mesures.

## Références

- M. Bousmah, *LLMography*, arXiv:2606.29437 : https://arxiv.org/abs/2606.29437
- Tarifs de l'API Claude : https://platform.claude.com/docs/en/about-claude/pricing
- Taux de change : https://www.exchange-rates.org/converter/usd-mad
