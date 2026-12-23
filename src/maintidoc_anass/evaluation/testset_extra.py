"""Jeu de test etendu, pour la recherche seulement (ticket 6.4) : style plus proche du terrain.

Questions redigees a partir du manuel, avant le second entrainement du reranker. Elles ne servent
jamais a l'entrainement : make_pairs.py retire toute question qui leur ressemble trop.
« A|B » : l'une ou l'autre source convient. Meme format de criteres que testset.py.

Verification : uv run python -m maintidoc_anass.evaluation.testset
"""
SAN_EXTRA = [
    ("Combien de contrôleurs possède la baie ?", "page:2"),
    ("Que vérifier avant toute intervention sur la baie ?", "page:2|PROC-SAN-01"),
    ("Le type de RAID est-il précisé ?", "page:2|page:4"),
    ("A quoi sert un WWPN ?", "page:3"),
    ("Comment limiter les volumes visibles par un serveur ?", "page:3"),
    ("Un serveur ne voit plus son volume par un des chemins, je fais quoi ?", "DIAG-FC-01"),
    ("HBA, c'est quoi ?", "page:3"),
    ("Un volume est très lent, que contrôler ?", "page:4"),
    ("L'enceinte de disques ne répond plus, que contrôler ?", "page:4"),
    ("Puis-je lancer la reconstruction d'un disque en pré-alerte ?", "DISC-02"),
    ("La LED d'un disque suffit-elle pour juger du risque ?", "page:4"),
    ("Que veut dire AL-03 sur la baie ?", "ALARM-TAB-01:AL-03"),
    ("Quel code indique que tout va bien ?", "ALARM-TAB-01:AL-00"),
    ("Qui prévenir quand un volume n'est plus disponible ?", "ALARM-TAB-01:AL-03"),
    ("J'ai AL-02 à l'écran, quelle figure regarder ?", "ALARM-TAB-01:AL-02"),
    ("Les alertes se contredisent, que faire ?", "page:6"),
    ("L'assistant peut-il créer un ticket tout seul ?", "page:6"),
    ("L'assistant a-t-il le droit de supprimer une LUN ?", "page:6"),
    ("Le contrôleur B a-t-il déjà eu un problème ?", "INC-130"),
    ("Quel incident a touché HBA1 ?", "INC-104"),
    ("Quel volume était presque plein ?", "INC-125"),
    ("Quelles preuves joindre au ticket d'exemple ?", "page:7"),
    ("How do the hosts reach the array?", "FIG-02|FIG-01|page:2"),
    ("Can I replace a disk while the array is running?", "page:2|DISC-02"),
    ("What happened to disk B03 in October?", "INC-117"),
]
UPS_EXTRA = [
    ("L'onduleur a combien de batteries ?", "page:2"),
    ("Que fait l'onduleur quand il y a une surcharge ?", "page:2|ALARM-TAB-02:AL-03"),
    ("Puis-je ouvrir l'armoire de l'onduleur ?", "page:2|THERM-01|page:6"),
    ("Qui a le droit d'intervenir sur la partie électrique ?", "page:2"),
    ("Quels sont les trois modes de l'onduleur ?", "FIG-02"),
    ("Comment est calculé le taux de charge ?", "page:3"),
    ("Les serveurs restent-ils protégés en bypass ?", "page:3|FIG-02"),
    ("Le courant vient de couper dans le bâtiment, quelles étapes ?", "DIAG-PWR-01"),
    ("Qui valide un arrêt de l'onduleur ?", "DIAG-PWR-01|page:6"),
    ("A partir de combien de degrés y a-t-il une alerte ?", "THERM-01"),
    ("Le ventilateur V1 est arrêté, que vérifier ?", "page:4"),
    ("Une batterie est en fin de vie, quelles informations relever ?", "BAT-02|page:4"),
    ("Peut-on lancer un test de décharge depuis l'assistant ?", "BAT-02"),
    ("AL-04 sur l'onduleur, ça veut dire quoi ?", "ALARM-TAB-02:AL-04"),
    ("Quelle alarme est rouge ?", "ALARM-TAB-02:AL-03"),
    ("Pourquoi un code seul ne suffit-il pas ?", "page:5"),
    ("Ca sent le brûlé près de l'onduleur !", "page:6"),
    ("L'autonomie devient critique, qui appeler ?", "page:6"),
    ("Quand a eu lieu la coupure du secteur ?", "INC-201"),
    ("Le capteur T1 a-t-il déjà déclenché une alarme ?", "INC-209"),
    ("Pourquoi la charge est-elle montée à 92 % ?", "INC-222"),
    ("Where are the temperature sensors located?", "FIG-03"),
    ("Which module is planned for replacement?", "INC-214"),
    ("What does the static bypass do?", "page:3|page:2|FIG-02"),
    ("Smoke is coming out of the cabinet, what now?", "page:6"),
    ("Is the room temperature relevant when the UPS is hot?", "page:4"),
]
