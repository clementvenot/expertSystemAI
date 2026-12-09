# Rapport de projet — Système expert médical

**Projet de Master 1 Informatique — Intelligence artificielle**

**Réalisation :** [Noms des membres du binôme]

**Année universitaire :** [À compléter]

## Résumé

Ce projet consiste à concevoir un système expert pédagogique appliqué à un domaine médical. Le programme représente les connaissances sous forme de faits et de règles de production, puis applique des stratégies d’inférence pour produire des hypothèses de maladies ou des alertes de profil. Le développement est présenté en quatre étapes : mise en place de plusieurs stratégies (Q1), résolution des conflits entre règles (Q2), contrôle de cohérence de la base de connaissances (Q3), puis explication des déductions (Q4).

La progression porte à la fois sur le moteur et sur les données. La base passe de 21 symptômes et 9 maladies en Q1 à 50 symptômes et 17 maladies dès Q2. Q3 conserve exactement les données de Q2 et ajoute un validateur. Q4 garde les mêmes quantités de connaissances et enrichit les règles avec des identifiants et des explications. Le programme reste un outil de démonstration : ses résultats sont des pistes déterminées par les règles enregistrées, et non des diagnostics médicaux.

## 1. Introduction

Un système expert est un programme qui exploite des connaissances représentées explicitement afin de résoudre un problème dans un domaine donné. Contrairement à un programme qui se limiterait à une suite de réponses codées en dur, il sépare généralement les connaissances du moteur qui les utilise.

Dans ce projet, le domaine choisi est celui des symptômes, des maladies possibles et des alertes de profil. Ce domaine se prête à une représentation par règles : certaines combinaisons de symptômes peuvent être associées à une hypothèse, tandis que des seuils d’âge, de température ou de durée peuvent déclencher une alerte. Cette représentation rend également le raisonnement consultable : on peut retrouver les faits et les règles qui ont conduit à une conclusion.

Les objectifs du projet sont de représenter les connaissances dans un format structuré, de mettre en œuvre un moteur d’inférence symbolique de type Zero+, de comparer plusieurs façons d’exploiter les règles, puis d’améliorer progressivement la fiabilité et l’explicabilité du système.

## 2. Principe du système et représentation des connaissances

Le système repose sur trois éléments :

1. **Une base de faits**, qui décrit les informations connues pour un patient.
2. **Une base de règles**, qui relie des conditions à une conclusion.
3. **Un moteur d’inférence**, qui cherche quelles règles peuvent s’appliquer aux faits.

Les connaissances sont conservées dans des fichiers JSON. Les principales rubriques sont les suivantes :

- `symptomes` : le vocabulaire des symptômes acceptés, par exemple `fievre` ou `toux_seche` ;
- `maladies` : les maladies connues et les symptômes qui leur sont associés ;
- `regles` : les règles qui permettent de déduire une maladie ;
- `regles_profil` : les règles qui produisent des alertes, par exemple à partir de la température ou de la durée ;
- `urgence` : les symptômes qui déclenchent un message de consultation rapide.

Un fait peut être représenté ainsi :

```json
{"patient": "P1", "type": "symptome", "valeur": "fievre"}
```

Il indique que le patient P1 présente le symptôme `fievre`. Une règle contient une liste de prémisses dans `si` et une conclusion dans `alors`. Par exemple, la règle de grippe illustrée en Q4 exige les symptômes `fievre`, `toux_seche` et `courbatures` pour produire la conclusion `maladie = grippe`.

Les variables, comme `$patient`, permettent de relier les prémisses au même patient. Ainsi, une règle ne doit pas combiner la fièvre d’une personne avec la toux d’une autre. Les conditions numériques peuvent aussi contenir des seuils, comme une température minimale ou une durée minimale.

Les informations saisies pour une exécution sont transformées en faits utilisés en mémoire par le moteur. Elles ne sont pas ajoutées au fichier JSON de connaissances : la base contient les connaissances générales du programme, pas les dossiers des patients.

## 3. Les stratégies d’inférence

### 3.1 Chaînage avant

Le chaînage avant part des faits connus. Le moteur cherche les règles dont toutes les prémisses sont satisfaites. Quand une règle s’applique, sa conclusion devient un nouveau fait. Le moteur recommence ensuite avec les faits enrichis, jusqu’à ce qu’aucune nouvelle conclusion ne puisse être produite.

Exemple : si les faits contiennent `fievre`, `toux_seche` et `courbatures`, la règle de grippe peut ajouter le fait `maladie = grippe`. Ce nouveau fait reste disponible pour la suite du raisonnement.

Cette stratégie est guidée par les données de départ : l’utilisateur fournit les informations du patient et le moteur explore les conséquences atteignables avec les règles.

### 3.2 Chaînage arrière

Le chaînage arrière part d’un objectif à prouver. Pour vérifier, par exemple, si l’objectif « P1 a la grippe » peut être établi, le moteur recherche une règle qui conclut à la grippe. Il essaie ensuite de prouver chacune des prémisses de cette règle à partir des faits disponibles ou d’autres règles.

Cette stratégie est guidée par les conclusions recherchées : elle explore les règles nécessaires pour prouver un objectif, plutôt que de déclencher toutes les règles possibles. Dans l’interface actuelle, les objectifs sont construits automatiquement à partir des conclusions des règles ; l’utilisateur ne choisit donc pas une seule maladie à examiner.

### 3.3 Chaînage par paquets

Le chaînage par paquets regroupe les règles selon le type de leur conclusion. Dans l’organisation actuelle, les règles de maladie sont traitées avant les règles d’alerte. Chaque groupe est ensuite traité avec le chaînage avant, et les faits produits sont transmis au groupe suivant.

Le découpage permet de structurer l’exécution, mais l’ordre des paquets compte : une conclusion produite dans un premier groupe peut être disponible lors du traitement du groupe suivant.

## 4. Progression des questions Q1 à Q4

| Version | Symptômes | Maladies | Règles maladie | Règles de profil | Urgences | Apport principal |
|---|---:|---:|---:|---:|---:|---|
| Q1 | 21 | 9 | 9 | 1 | 2 | Trois stratégies d’inférence |
| Q2 | 50 | 17 | 25 | 4 | 2 | Résolution des conflits |
| Q3 | 50 | 17 | 25 | 4 | 2 | Vérification de cohérence |
| Q4 | 50 | 17 | 25 | 4 | 2 | Explication des déductions |

### 4.1 Q1 — Mettre en place les stratégies

Q1 établit la représentation par faits et règles, puis propose les trois stratégies décrites précédemment. À ce stade, le moteur peut raisonner de plusieurs façons, mais il n’a pas encore de critère explicite pour départager plusieurs règles applicables en même temps.

### 4.2 Q2 — Résoudre les conflits entre règles

Un conflit apparaît lorsque plusieurs règles sont applicables à partir des faits disponibles. Q2 ajoute deux critères :

- **Plus de prémisses** : privilégier la règle qui comporte le plus de conditions satisfaites.
- **Faits les plus récents** : privilégier la règle qui utilise le fait ayant le plus grand ordre d’insertion dans la mémoire.

La récence correspond à un ordre logique des faits, pas à une date ou une heure réelle. De plus, les symptômes saisis sont dédupliqués à l’aide d’ensembles dans l’implémentation actuelle ; leur ordre interne n’est donc pas nécessairement celui de la saisie de l’utilisateur.

Le critère de conflit choisit quelle règle déclencher en premier. Il ne signifie pas que les autres hypothèses sont supprimées. Si deux règles restent applicables, le moteur peut finir par produire les deux conclusions.

Q2 enrichit aussi les données : elle ajoute 29 symptômes, 8 maladies, 16 règles maladie et 3 règles de profil, pour atteindre 50 symptômes, 17 maladies, 25 règles maladie et 4 règles de profil. Les nouvelles maladies sont la migraine, la déshydratation, le reflux gastro-œsophagien, la conjonctivite, la constipation, la dermatite de contact, la lombalgie et la laryngite.

### 4.3 Q3 — Contrôler la cohérence de la base

Q3 reprend les données et les stratégies de Q2, mais ajoute un validateur exécuté au chargement de la base. Le fichier JSON de Q3 contient les mêmes connaissances que celui de Q2 : l’évolution porte sur le contrôle, et non sur les données médicales.

Le validateur vérifie notamment :

- l’unicité des symptômes et des identifiants de maladies ;
- l’existence des symptômes référencés par les maladies, les règles et la liste des urgences ;
- l’existence des maladies et des alertes référencées par les règles ;
- la forme des prémisses et des conclusions ;
- le type des conditions numériques et la validité de leurs bornes, par exemple `minimum ≤ maximum` ;
- l’absence de prémisses répétées et de règles exactement dupliquées.

Par exemple, si une règle référence `symptome_inconnu` alors que ce terme n’existe pas dans le vocabulaire des symptômes, le validateur signale une référence inconnue et la base n’est pas utilisée pour l’inférence. Il vérifie la cohérence structurelle et référentielle ; il ne possède pas de dictionnaire pour reconnaître les fautes d’orthographe si une faute est remplacée de façon cohérente partout.

### 4.4 Q4 — Expliquer les déductions

Q4 conserve le contrôle de cohérence de Q3 et ajoute à chaque règle un identifiant unique et un texte d’explication. Lorsqu’une règle produit une nouvelle conclusion, le moteur peut enregistrer :

- l’identifiant et l’explication de la règle ;
- les faits utilisés pour satisfaire ses prémisses ;
- la conclusion obtenue ;
- la stratégie employée ;
- le critère de conflit et les règles candidates, le cas échéant ;
- le paquet traité pour le chaînage par paquets.

Après l’exécution, l’utilisateur peut demander aucune explication (`n`), une explication abrégée (`a`) ou une explication détaillée (`d`). Si aucune maladie n’est déduite, Q4 peut également afficher les prémisses qui manquent pour les règles maladie. Cela signifie qu’aucune règle n’a pu conclure à partir des faits saisis, et non que les maladies concernées sont impossibles.

Les symptômes d’urgence sont vérifiés directement par rapport à la liste `urgence` ; ils ne sont pas nécessairement produits par une règle maladie. Q4 ajoute donc une trace spécifique pour expliquer ce déclenchement.

## 5. Exemple de raisonnement de bout en bout

Considérons le patient P1 avec les informations suivantes :

- symptômes : `fievre`, `toux`, `toux_seche` et `courbatures` ;
- âge : 30 ans ;
- température : 37 °C ;
- durée des symptômes : 2 jours.

Deux règles maladie peuvent alors s’appliquer :

1. **Grippe** : fièvre + toux sèche + courbatures, soit trois prémisses.
2. **Bronchite** : toux + fièvre, soit deux prémisses.

Avec le critère « plus de prémisses », la règle de grippe est déclenchée en premier, car elle a trois conditions contre deux pour la règle de bronchite. La conclusion « Grippe » est ajoutée aux faits. La règle de bronchite peut ensuite être déclenchée elle aussi : le résultat peut donc contenir **Grippe et Bronchite** comme hypothèses simultanées.

Les données de température, d’âge et de durée ne satisfont pas les seuils d’alerte de profil de cet exemple. En Q4, une explication détaillée peut montrer l’identifiant de la règle, les trois symptômes utilisés pour la grippe, sa conclusion et les informations relatives au choix de la règle. Elle ne transforme pas ces hypothèses en diagnostic.

## 6. Vérification du fonctionnement

Les versions Q3 et Q4 disposent de tests automatisés ciblés. Les tests de Q3 vérifient notamment qu’une base correcte passe la validation, qu’une référence à un symptôme inconnu est signalée, qu’un intervalle numérique inversé est refusé, qu’une règle dupliquée est détectée et qu’une base incohérente est rejetée au chargement.

Les tests de Q4 vérifient les traces produites par les trois stratégies, la présence des prémisses et des conclusions dans les explications, les informations de conflit et l’affichage des prémisses manquantes lorsqu’aucune maladie n’est déduite. Au moment de la rédaction, les 5 tests de Q3 et les 12 tests de Q4 réussissent.

Ces tests confirment le comportement logiciel des cas vérifiés. Ils ne constituent pas une validation médicale des règles.

## 7. Limites et pistes d’amélioration

Le système dépend directement des connaissances inscrites dans ses fichiers JSON. Une règle erronée ou incomplète peut donc conduire à une conclusion erronée ou à l’absence de conclusion. Le contrôle de cohérence repère des problèmes de structure et des références invalides, mais il ne juge ni la pertinence clinique ni la vérité médicale d’une association.

Le moteur ne calcule pas de probabilité ou de niveau de confiance. Il applique les règles déterministes présentes dans la base et peut afficher plusieurs hypothèses compatibles. Une absence de résultat signifie seulement qu’aucune règle n’a correspondu aux faits disponibles.

Le vocabulaire des symptômes repose sur des identifiants exacts. Si `fievre` est remplacé par `fieve` dans un seul endroit, le validateur peut détecter une référence inconnue. Si le même changement est effectué partout dans les données concernées, le validateur ne peut pas savoir que le nouveau terme est une faute : il vérifie les correspondances, pas l’orthographe.

Parmi les prolongements possibles figurent une validation médicale des règles par des personnes compétentes, une meilleure gestion des saisies inconnues, une détection de fautes de frappe, une interface plus conviviale et l’ajout de tests portant aussi sur les moteurs Q1 et Q2.

## 8. Lancement des programmes

Depuis la racine du dépôt, les moteurs peuvent être lancés avec Python 3, par exemple :

```bash
python3 "question 1/chainage_avant.py"
python3 "question 2/chainage_avant.py"
python3 "question 3/chainage_avant.py"
python3 "question 4/chainage_avant.py"
```

Les fichiers `chainage_arriere.py` et `chainage_paquets.py` peuvent être lancés de la même manière en remplaçant `chainage_avant.py` par le nom du moteur souhaité. En Q2, Q3 et Q4, l’utilisateur choisit également le critère de résolution des conflits. Q3 peut être vérifiée séparément avec :

```bash
python3 "question 3/coherence.py"
```

## Conclusion

Le projet fait évoluer un système expert médical pédagogique en quatre étapes complémentaires. Q1 met en place les stratégies d’inférence ; Q2 organise le choix des règles applicables ; Q3 vérifie la qualité structurelle et les références de la base ; Q4 rend les déductions observables et plus faciles à expliquer. La base de connaissances s’enrichit principalement en Q2, tandis que Q3 et Q4 renforcent les garanties et la transparence du programme sans ajouter de nouvelles maladies.

La séparation entre les données, les règles et le moteur rend le système réutilisable et compréhensible. Elle souligne également sa limite essentielle : un moteur peut appliquer correctement des règles tout en produisant des hypothèses médicalement inexactes si les connaissances fournies ne sont pas validées. Le système doit donc être présenté comme un support pédagogique de raisonnement symbolique, et non comme un outil de diagnostic.
