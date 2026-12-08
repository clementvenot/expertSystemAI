SYSTEME EXPERT MEDICAL
====================

Le projet est un système expert médical simple. Il représente les connaissances
par des faits et des règles de production, puis applique différentes stratégies
d'inférence : chaînage avant, chaînage arrière et chaînage par paquets.

Lancement
---------

Depuis le dossier du projet, lancer l'un des moteurs avec Python 3 :

    /usr/local/bin/python3 chainage_avant.py
    /usr/local/bin/python3 chainage_arriere.py
    /usr/local/bin/python3 chainage_paquets.py

Chaque programme demande les informations du patient et les symptômes. La base
de connaissances est chargée depuis data/medical_knowledge.json.

Version de travail pour la question 2
-------------------------------------

Les copies modifiées se lancent depuis la racine du projet avec :

    /usr/local/bin/python3 "question 2/chainage_avant.py"
    /usr/local/bin/python3 "question 2/chainage_arriere.py"
    /usr/local/bin/python3 "question 2/chainage_paquets.py"

Ces copies demandent aussi le critère de résolution des conflits à utiliser.

Version de travail pour la question 3
-------------------------------------

Les moteurs avec contrôle de cohérence se lancent depuis la racine du projet :

    /usr/local/bin/python3 "question 3/chainage_avant.py"
    /usr/local/bin/python3 "question 3/chainage_arriere.py"
    /usr/local/bin/python3 "question 3/chainage_paquets.py"

Chaque moteur vérifie la base avant toute inférence. Pour lancer uniquement la
vérification :

    /usr/local/bin/python3 "question 3/coherence.py"

Critères de cohérence utilisés :
- symptômes et identifiants de maladies déclarés une seule fois;
- symptômes associés aux maladies, aux règles et aux urgences connus;
- références aux maladies et alertes valides dans les règles;
- prémisses et conclusions correctement formées, avec des bornes numériques
  valides et non contradictoires;
- absence de prémisses répétées et de règles exactement dupliquées.

Version de travail pour la question 4
-------------------------------------

Les moteurs Q4 conservent les contrôles de cohérence et ajoutent des traces
d'inférence. Les règles de data/medical_knowledge.json portent un identifiant
et un texte d'explication. Après l'affichage des résultats, l'utilisateur peut
demander une explication abrégée ou détaillée; si aucune maladie n'est déduite,
les prémisses manquantes sont également indiquées.

    /usr/local/bin/python3 "question 4/chainage_avant.py"
    /usr/local/bin/python3 "question 4/chainage_arriere.py"
    /usr/local/bin/python3 "question 4/chainage_paquets.py"

Représentation des connaissances
--------------------------------

Un fait est un dictionnaire avec notamment les champs patient, type et valeur.
Par exemple :

    {"patient": "patient1", "type": "symptome", "valeur": "fievre"}

Une règle contient une liste de prémisses dans "si" et une conclusion dans
"alors". Toutes les prémisses d'une règle doivent être satisfaites pour
produire sa conclusion. Les variables commencent par "$" (par exemple
"$patient") et permettent de relier plusieurs faits au même patient. Les
conditions numériques peuvent utiliser des bornes "minimum" et "maximum".

Les trois stratégies réutilisent cette représentation de faits et de règles.
Le chaînage arrière demande en plus des objectifs à prouver. Le chaînage par
paquets demande une organisation ordonnée des groupes de règles.

1. Chaînage avant
-----------------

Déroulement :
1. Le moteur part des faits initiaux saisis pour le patient.
2. Il parcourt les règles et vérifie si toutes leurs prémisses correspondent
   aux faits connus.
3. Il ajoute les conclusions nouvelles aux faits connus et à la file de travail.
4. Il continue jusqu'à ce qu'il n'y ait plus de nouveaux faits à examiner.

Activation : automatique à partir des faits initiaux; aucun objectif n'a besoin
d'être demandé. Le moteur peut déduire toutes les conclusions atteignables avec
les règles fournies.

Conséquence sur le langage : aucune syntaxe différente n'est nécessaire. Les
règles restent exprimées sous la forme "si/alors"; les variables et les bornes
numériques sont évaluées pendant la vérification des prémisses.

2. Chaînage arrière
-------------------

Déroulement :
1. Le moteur reçoit un objectif et vérifie d'abord s'il correspond à un fait
   déjà connu ou déduit.
2. Sinon, il cherche une règle dont la conclusion peut produire cet objectif.
3. Il tente récursivement de prouver chacune des prémisses de cette règle.
4. Si toutes les prémisses sont prouvées, il ajoute la conclusion déduite.
   Les objectifs déjà examinés dans la branche courante sont détectés pour
   éviter une récursion cyclique.

Activation : guidée par les objectifs. Dans le programme principal, les objectifs
sont construits à partir des conclusions des règles pour le patient saisi.

Conséquence sur le langage : les faits et les règles gardent la même syntaxe
"si/alors". Il faut toutefois fournir les objectifs à prouver; seules les règles
utiles à ces objectifs sont explorées.

3. Chaînage par paquets
-----------------------

Déroulement :
1. Les règles sont regroupées selon le type de leur conclusion (par exemple
   "maladie" ou "alerte").
2. Les paquets sont exécutés l'un après l'autre.
3. Chaque paquet est traité par le moteur de chaînage avant; les faits obtenus
   sont transmis au paquet suivant.

Activation : le premier paquet démarre à partir des faits initiaux. Chaque
paquet suivant est exécuté après le précédent. Dans la construction actuelle,
les conclusions de type "maladie" sont traitées avant celles de type "alerte".

Conséquence sur le langage : les règles gardent le même format. Il faut en plus
définir le regroupement des règles et l'ordre des paquets; cet ordre peut
influencer les faits disponibles lorsqu'un paquet est exécuté. À l'intérieur
d'un paquet, le moteur ne définit pas de priorité métier entre les règles.

Éléments à développer ou à documenter
-------------------------------------

La question 3 ajoute le contrôle des critères de cohérence listés ci-dessus :
une base invalide est signalée et n'est pas utilisée pour l'inférence. Les
différentes maladies possibles ne sont pas considérées comme contradictoires,
car plusieurs pistes peuvent coexister dans cette application.

Les copies de travail dans question 2/ ajoutent deux critères de résolution des
conflits, choisis au lancement : la règle avec le plus de prémisses et celle
dont les prémisses utilisent les faits les plus récents. Le chaînage par paquets
transmet le critère au chaînage avant de chaque paquet. Le chaînage arrière
compare les règles qui peuvent prouver l'objectif; pour la récence, il utilise
l'ordre des faits connus et des faits obtenus pendant les preuves. Les moteurs
originaux à la racine et les versions des questions 1 et 2 ne sont pas modifiés.
La question 4 ajoute des explications construites à partir des traces de
déduction et des descriptions des règles.
