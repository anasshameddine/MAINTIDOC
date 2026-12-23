# Prompts pour les images explicatives

Un prompt par image, à coller dans ChatGPT **un par un**. Chaque prompt est complet : le style est répété pour que les images se ressemblent.

**Avant de garder une image, vérifie le texte, les chiffres et le sens des flèches.** Les générateurs d'images font des fautes. Pour corriger, écris : « Garde la même image, corrige seulement ce texte : … ». Enregistre-la ensuite dans `docs/images` avec le nom indiqué.

| Image | Usage | Nom du fichier |
|---|---|---|
| 00. Architecture générale | README et soutenance | `00_architecture.png` |
| 01. Ticket 1 : du PDF à l'index | Fiche de révision | `01_ticket1_index.png` |
| 02. Ticket 2 : trouver le bon passage | Fiche de révision | `02_ticket2_recherche.png` |
| 03. Ticket 3 : un superviseur et deux agents | Fiche de révision | `03_ticket3_agents.png` |
| 04. Ticket 4 : des tickets validés par un humain | Fiche de révision | `04_ticket4_mcp.png` |
| 05. Ticket 5 : sécurité | Fiche de révision | `05_ticket5_securite.png` |
| 06. Ticket 6 : mesurer et améliorer | Fiche de révision | `06_ticket6_evaluation.png` |
| 07. Ticket 7 : déployer et surveiller | Fiche de révision | `07_ticket7_deploiement.png` |
| 08. Bilan : marché, partiel, pas marché | README et soutenance | `08_bilan.png` |
| 09. Le parcours d'une question | Révision, la plus utile pour l'oral | `09_parcours_question.png` |
| 10. Les mesures expliquées | Révision | `10_fiche_mesures.png` |

## 00. Architecture générale

```text
Crée une image.
TITRE : « MaintiDoc : architecture générale »

Dessine un schéma de haut en bas, en 5 rangées :
1. Rangée « Utilisateurs » : « Technicien » et « Responsable ».
2. Rangée « Interfaces » : « Web (Gradio) », « Telegram », « Discord ».
3. Rangée « Sécurité » : « Connexion et rôle », puis « Détection d'injection ».
4. Rangée « Orchestration LangGraph » : en haut, au centre, une grande carte « Superviseur ». Juste en dessous, quatre cartes alignées de gauche à droite : « Clarification », « Agent Documentation », « Agent Maintenance », « Validation humaine ».
5. Rangée « Données et modèles », de gauche à droite : « Qdrant : texte et images », « Qwen2.5 3B (Ollama) », « Serveur MCP », « SQLite : historique et tickets ».

FLÈCHES, seulement celles-ci :
- une flèche simple vers le bas entre les rangées 1 et 2, 2 et 3, puis de la rangée 3 au « Superviseur »
- une flèche double entre le « Superviseur » et chacune des quatre cartes en dessous
- « Agent Documentation » vers « Qdrant »
- « Agent Documentation » vers « Qwen2.5 3B »
- « Agent Maintenance » vers « Serveur MCP »
- « Validation humaine » vers « Serveur MCP »
- « Serveur MCP » vers « SQLite »
- « Superviseur » vers une carte verte à droite : « Réponse avec sources »
Aucune flèche entre « Qdrant » et « Qwen2.5 3B », ni entre « Qwen2.5 3B » et « Serveur MCP ». Aucune flèche entre « Qwen2.5 3B » et le « Superviseur ».

En bas, un bandeau : « Docker Compose : application, Qdrant, MLflow. Ollama reste sur Windows. »

STYLE : infographie pédagogique plate et propre, format paysage 16:9, haute résolution, fond blanc. Cartes aux coins arrondis avec bordure fine, icônes simples, flèches bleu marine. Couleurs : bleu marine #0A1524 pour les titres, vert #06BF7D pour ce qui marche, orange #E0A030 pour ce qui est partiel, rouge #A8231B pour ce qui n'a pas marché. Police sans empattement, texte grand et lisible.
RÈGLES : écris tous les textes en français, exactement comme ci-dessus, avec les accents. N'ajoute aucun texte, chiffre, logo ou élément. Si la place manque, agrandis les cartes au lieu de réduire le texte.
```

## 01. Ticket 1 : du PDF à l'index

```text
Crée une image.
TITRE : « Ticket 1 : du PDF à l'index »

En haut, un schéma horizontal avec des flèches, une icône par étape :
« Manuel PDF » → « Texte, tableaux, figures » → « Vecteurs (bge-m3, CLIP) » → « Qdrant »

Au milieu, trois colonnes côte à côte :
1. Colonne verte, coche, titre « Ce qui marche »
   - 2 manuels : SAN et UPS
   - 118 passages, 10 figures
   - Page et source gardées
2. Colonne rouge, croix, titre « Difficultés ou manques »
   - Seulement 2 manuels et 1 document réservé
   - 30 à 50 documents étaient prévus
3. Colonne orange, flèche montante, titre « À améliorer »
   - Ajouter d'autres manuels

En bas, un bandeau bleu marine : « À savoir expliquer : embedding, vecteur, collection, métadonnées »

STYLE : infographie pédagogique plate et propre, format paysage 16:9, haute résolution, fond blanc. Cartes aux coins arrondis avec bordure fine, icônes simples, flèches bleu marine. Couleurs : bleu marine #0A1524 pour les titres, vert #06BF7D pour ce qui marche, orange #E0A030 pour ce qui est partiel, rouge #A8231B pour ce qui n'a pas marché. Police sans empattement, texte grand et lisible.
RÈGLES : écris tous les textes en français, exactement comme ci-dessus, avec les accents. N'ajoute aucun texte, chiffre, logo ou élément. Si la place manque, agrandis les cartes au lieu de réduire le texte.
```

## 02. Ticket 2 : trouver le bon passage

```text
Crée une image.
TITRE : « Ticket 2 : trouver le bon passage »

En haut, un schéma horizontal avec des flèches, une icône par étape :
« Question » → « Filtre des droits » → « 20 candidats » → « Reranker » → « Fusion RRF » → « 5 passages »

Au milieu, trois colonnes côte à côte :
1. Colonne verte, coche, titre « Ce qui marche »
   - OCR des figures
   - Droits appliqués avant la recherche
   - Le bon passage est souvent dans les 5 premiers
2. Colonne rouge, croix, titre « Difficultés ou manques »
   - La photo retrouve une figure, elle n'est pas interprétée
   - Le reranker ne lit que du texte
3. Colonne orange, flèche montante, titre « À améliorer »
   - Faire lire la photo par un modèle vision

En bas, un bandeau bleu marine : « À savoir expliquer : recherche vectorielle, reranker, RRF, OCR »

STYLE : infographie pédagogique plate et propre, format paysage 16:9, haute résolution, fond blanc. Cartes aux coins arrondis avec bordure fine, icônes simples, flèches bleu marine. Couleurs : bleu marine #0A1524 pour les titres, vert #06BF7D pour ce qui marche, orange #E0A030 pour ce qui est partiel, rouge #A8231B pour ce qui n'a pas marché. Police sans empattement, texte grand et lisible.
RÈGLES : écris tous les textes en français, exactement comme ci-dessus, avec les accents. N'ajoute aucun texte, chiffre, logo ou élément. Si la place manque, agrandis les cartes au lieu de réduire le texte.
```

## 03. Ticket 3 : un superviseur et deux agents

```text
Crée une image.
TITRE : « Ticket 3 : un superviseur et deux agents »

En haut, un schéma horizontal avec des flèches, une icône par étape :
« Question » → « Superviseur » → « Agent Documentation » et « Agent Maintenance » → retour au « Superviseur » → « Réponse »

Au milieu, trois colonnes côte à côte :
1. Colonne verte, coche, titre « Ce qui marche »
   - Demande une précision si le code est ambigu
   - Refuse si la réponse n'est pas dans le manuel
   - 8 étapes au maximum
2. Colonne rouge, croix, titre « Difficultés ou manques »
   - Le superviseur suit des règles et des mots-clés
   - Une formulation inhabituelle peut le tromper
3. Colonne orange, flèche montante, titre « À améliorer »
   - Tester plus de formulations

En bas, un bandeau bleu marine : « À savoir expliquer : état, nœud, transition, interruption »

STYLE : infographie pédagogique plate et propre, format paysage 16:9, haute résolution, fond blanc. Cartes aux coins arrondis avec bordure fine, icônes simples, flèches bleu marine. Couleurs : bleu marine #0A1524 pour les titres, vert #06BF7D pour ce qui marche, orange #E0A030 pour ce qui est partiel, rouge #A8231B pour ce qui n'a pas marché. Police sans empattement, texte grand et lisible.
RÈGLES : écris tous les textes en français, exactement comme ci-dessus, avec les accents. N'ajoute aucun texte, chiffre, logo ou élément. Si la place manque, agrandis les cartes au lieu de réduire le texte.
```

## 04. Ticket 4 : des tickets validés par un humain

```text
Crée une image.
TITRE : « Ticket 4 : des tickets validés par un humain »

En haut, un schéma horizontal avec des flèches, une icône par étape :
« Brouillon » → « Validation humaine » → « Jeton signé » → « Serveur MCP » → « Ticket créé »

Au milieu, trois colonnes côte à côte :
1. Colonne verte, coche, titre « Ce qui marche »
   - Aucun ticket sans accord humain
   - Pas de doublon
   - Chaque action est enregistrée
2. Colonne rouge, croix, titre « Difficultés ou manques »
   - Base SQLite de démonstration
   - Pas de vrai logiciel de maintenance
3. Colonne orange, flèche montante, titre « À améliorer »
   - Connecter un vrai outil de tickets

En bas, un bandeau bleu marine : « À savoir expliquer : MCP, HMAC, idempotence, audit »

STYLE : infographie pédagogique plate et propre, format paysage 16:9, haute résolution, fond blanc. Cartes aux coins arrondis avec bordure fine, icônes simples, flèches bleu marine. Couleurs : bleu marine #0A1524 pour les titres, vert #06BF7D pour ce qui marche, orange #E0A030 pour ce qui est partiel, rouge #A8231B pour ce qui n'a pas marché. Police sans empattement, texte grand et lisible.
RÈGLES : écris tous les textes en français, exactement comme ci-dessus, avec les accents. N'ajoute aucun texte, chiffre, logo ou élément. Si la place manque, agrandis les cartes au lieu de réduire le texte.
```

## 05. Ticket 5 : sécurité

```text
Crée une image.
TITRE : « Ticket 5 : sécurité »

En haut, un schéma horizontal avec des flèches, une icône par étape :
« Connexion » → « Rôle » → « Documents autorisés » → « Détection d'injection » → « Journal »

Au milieu, trois colonnes côte à côte :
1. Colonne verte, coche, titre « Ce qui marche »
   - 24 vérifications sur 24 réussies
   - Mots de passe hachés
   - Un technicien ne voit pas le document réservé
2. Colonne rouge, croix, titre « Difficultés ou manques »
   - La détection repose sur des motifs connus
   - Une attaque nouvelle peut passer
3. Colonne orange, flèche montante, titre « À améliorer »
   - Tester plus d'attaques

En bas, un bandeau bleu marine : « À savoir expliquer : argon2, RBAC, injection de prompt, moindre privilège »

STYLE : infographie pédagogique plate et propre, format paysage 16:9, haute résolution, fond blanc. Cartes aux coins arrondis avec bordure fine, icônes simples, flèches bleu marine. Couleurs : bleu marine #0A1524 pour les titres, vert #06BF7D pour ce qui marche, orange #E0A030 pour ce qui est partiel, rouge #A8231B pour ce qui n'a pas marché. Police sans empattement, texte grand et lisible.
RÈGLES : écris tous les textes en français, exactement comme ci-dessus, avec les accents. N'ajoute aucun texte, chiffre, logo ou élément. Si la place manque, agrandis les cartes au lieu de réduire le texte.
```

## 06. Ticket 6 : mesurer et améliorer

```text
Crée une image.
TITRE : « Ticket 6 : mesurer et améliorer »

En haut, un schéma horizontal avec des flèches, une icône par étape :
« Jeu de test » → « Mesures » → « Entraînement du reranker » → « Comparaison » → « Choix »

Au milieu, trois colonnes côte à côte :
1. Colonne verte, coche, titre « Ce qui marche »
   - Recall@5 : 0,947 → 0,980
   - nDCG@5 : 0,823 → 0,880
   - Exactitude : 0,72 → 0,76
2. Colonne rouge, croix, titre « Difficultés ou manques »
   - Reranker v2 : pas meilleur que la v1
   - Gain de l'entraînement seul : non prouvé
   - Citations : 73 % de précision, objectif 90 %
3. Colonne orange, flèche montante, titre « À améliorer »
   - Plus de questions de test
   - Un modèle de réponse plus grand

En bas, un bandeau bleu marine : « À savoir expliquer : Recall@5, nDCG@5, MRR@10, fine-tuning »

STYLE : infographie pédagogique plate et propre, format paysage 16:9, haute résolution, fond blanc. Cartes aux coins arrondis avec bordure fine, icônes simples, flèches bleu marine. Couleurs : bleu marine #0A1524 pour les titres, vert #06BF7D pour ce qui marche, orange #E0A030 pour ce qui est partiel, rouge #A8231B pour ce qui n'a pas marché. Police sans empattement, texte grand et lisible.
RÈGLES : écris tous les textes en français, exactement comme ci-dessus, avec les accents. N'ajoute aucun texte, chiffre, logo ou élément. Si la place manque, agrandis les cartes au lieu de réduire le texte.
```

## 07. Ticket 7 : déployer et surveiller

```text
Crée une image.
TITRE : « Ticket 7 : déployer et surveiller »

En haut, un schéma horizontal avec des flèches, une icône par étape :
« Code » → « Image Docker » → « Docker Compose » → « Application, Qdrant, MLflow » → « Surveillance »

Au milieu, trois colonnes côte à côte :
1. Colonne verte, coche, titre « Ce qui marche »
   - Une seule commande pour tout lancer
   - 12 scénarios sur 12 réussis dans Docker
   - Temps, refus et erreurs visibles
2. Colonne rouge, croix, titre « Difficultés ou manques »
   - Ollama reste hors de Docker
   - Pas d'alerte automatique
   - Pas de tests automatiques à chaque commit
3. Colonne orange, flèche montante, titre « À améliorer »
   - Ajouter une CI et des alertes

En bas, un bandeau bleu marine : « À savoir expliquer : image, conteneur, volume, MLflow, p95 »

STYLE : infographie pédagogique plate et propre, format paysage 16:9, haute résolution, fond blanc. Cartes aux coins arrondis avec bordure fine, icônes simples, flèches bleu marine. Couleurs : bleu marine #0A1524 pour les titres, vert #06BF7D pour ce qui marche, orange #E0A030 pour ce qui est partiel, rouge #A8231B pour ce qui n'a pas marché. Police sans empattement, texte grand et lisible.
RÈGLES : écris tous les textes en français, exactement comme ci-dessus, avec les accents. N'ajoute aucun texte, chiffre, logo ou élément. Si la place manque, agrandis les cartes au lieu de réduire le texte.
```

## 08. Bilan : marché, partiel, pas marché

```text
Crée une image.
TITRE : « MaintiDoc : le bilan »

Dessine une grille de 3 colonnes de même largeur, avec 6 petites cartes par colonne, une icône par carte.

Colonne verte, coche, « Ce qui a marché » :
- « Réponses avec la page source »
- « Demande de précision sur AL-01 »
- « Ticket créé après accord humain »
- « Sécurité : 24 sur 24 »
- « Web, Telegram et Discord »
- « Tout démarre avec Docker Compose »

Colonne orange, symbole attention, « Ce qui marche en partie » :
- « Exactitude des réponses : 0,76 »
- « Précision des citations : 73 % »
- « Photo : retrouve la figure, sans l'interpréter »
- « Entraînement du reranker : gain non prouvé »
- « Corpus : 3 documents »
- « Ollama hors de Docker »

Colonne rouge, croix, « Ce qui n'a pas marché ou manque » :
- « Appel vocal : trop lent, en pause »
- « Reranker v2 : écarté »
- « Prompt avec plus de règles : moins exact »
- « Deux urgences refusées à tort »
- « Pas de tests automatiques (CI) »
- « WhatsApp : pas commencé »

STYLE : infographie pédagogique plate et propre, format paysage 16:9, haute résolution, fond blanc. Cartes aux coins arrondis avec bordure fine, icônes simples, flèches bleu marine. Couleurs : bleu marine #0A1524 pour les titres, vert #06BF7D pour ce qui marche, orange #E0A030 pour ce qui est partiel, rouge #A8231B pour ce qui n'a pas marché. Police sans empattement, texte grand et lisible.
RÈGLES : écris tous les textes en français, exactement comme ci-dessus, avec les accents. N'ajoute aucun texte, chiffre, logo ou élément. Si la place manque, agrandis les cartes au lieu de réduire le texte.
```

## 09. Le parcours d'une question

```text
Crée une image.
TITRE : « Que se passe-t-il quand je demande : Que signifie AL-01 ? »

Dessine un chemin en serpentin, avec 8 étapes numérotées, une icône et une phrase par étape :
1. « Connexion : le rôle décide des documents visibles »
2. « Garde : la question n'est pas une attaque »
3. « Superviseur : AL-01 existe sur SAN et UPS »
4. « Clarification : quel équipement ? »
5. « Recherche : 20 passages trouvés dans Qdrant »
6. « Reranker et fusion : 5 passages gardés »
7. « Qwen2.5 rédige avec ces passages seulement »
8. « Vérification des citations, puis réponse avec la page »

Entre les étapes 4 et 5, dessine un utilisateur qui répond : « UPS ».
En bas, un bandeau rouge clair : « Aucun passage fiable : l'assistant refuse au lieu d'inventer. »

STYLE : infographie pédagogique plate et propre, format paysage 16:9, haute résolution, fond blanc. Cartes aux coins arrondis avec bordure fine, icônes simples, flèches bleu marine. Couleurs : bleu marine #0A1524 pour les titres, vert #06BF7D pour ce qui marche, orange #E0A030 pour ce qui est partiel, rouge #A8231B pour ce qui n'a pas marché. Police sans empattement, texte grand et lisible.
RÈGLES : écris tous les textes en français, exactement comme ci-dessus, avec les accents. N'ajoute aucun texte, chiffre, logo ou élément. Si la place manque, agrandis les cartes au lieu de réduire le texte.
```

## 10. Les mesures expliquées

```text
Crée une image.
TITRE : « Comprendre les mesures en une page »

Dessine 6 cartes, 3 par ligne. Chaque carte a une icône, un nom en grand, une phrase et un résultat en vert.
1. « Recall@5 » : « Les bons passages sont-ils dans les 5 premiers ? » Résultat : « 0,980 »
2. « nDCG@5 » : « Sont-ils bien classés, en haut de la liste ? » Résultat : « 0,880 »
3. « MRR@10 » : « À quel rang arrive le premier bon passage ? » Résultat : « 0,856 »
4. « Exactitude » : « La réponse dit-elle ce que dit le manuel ? » Résultat : « 0,76 »
5. « Précision des citations » : « Les sources citées sont-elles les bonnes ? » Résultat : « 0,73 »
6. « Rappel des citations » : « A-t-on cité toutes les sources utiles ? » Résultat : « 0,79 »

En bas, un bandeau : « Recherche : 76 questions. Réponses : 27 questions. Plus c'est proche de 1, mieux c'est. »

STYLE : infographie pédagogique plate et propre, format paysage 16:9, haute résolution, fond blanc. Cartes aux coins arrondis avec bordure fine, icônes simples, flèches bleu marine. Couleurs : bleu marine #0A1524 pour les titres, vert #06BF7D pour ce qui marche, orange #E0A030 pour ce qui est partiel, rouge #A8231B pour ce qui n'a pas marché. Police sans empattement, texte grand et lisible.
RÈGLES : écris tous les textes en français, exactement comme ci-dessus, avec les accents. N'ajoute aucun texte, chiffre, logo ou élément. Si la place manque, agrandis les cartes au lieu de réduire le texte.
```
