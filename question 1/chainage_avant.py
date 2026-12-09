"""Moteur de chaînage avant en largeur."""

import json
from collections import deque
from pathlib import Path


FICHIER_JSON = Path(__file__).parent / "data" / "medical_knowledge.json"


def charger_base():
    # Le chemin est construit depuis ce fichier pour que le moteur puisse être
    # lancé depuis n'importe quel répertoire de travail.
    with FICHIER_JSON.open(encoding="utf-8") as fichier:
        return json.load(fichier)


def remplacer_variables(fait, variables):
    # Une conclusion contenant "$patient" devient un fait concret, par exemple
    # {"patient": "P1", ...}, après l'application des prémisses.
    return {
        cle: variables.get(valeur, valeur)
        for cle, valeur in fait.items()
    }


def correspond(fait, condition, variables):
    # Chaque champ doit correspondre. Les chaînes "$..." relient les faits au
    # même patient et les dictionnaires expriment des bornes numériques.
    for cle, valeur in condition.items():
        if isinstance(valeur, str) and valeur.startswith("$"):
            if valeur in variables and variables[valeur] != fait.get(cle):
                return False
        elif isinstance(valeur, dict):
            nombre = fait.get(cle)
            if not isinstance(nombre, (int, float)):
                return False
            if "minimum" in valeur and nombre < valeur["minimum"]:
                return False
            if "maximum" in valeur and nombre > valeur["maximum"]:
                return False
        elif fait.get(cle) != valeur:
            return False
    return True


def chainage_avant(faits, regles):
    # Les tuples rendent les faits hashables et éliminent les doublons;
    # la file sert d'agenda pour examiner les faits jusqu'au point fixe.
    faits = {tuple(sorted(fait.items())) for fait in faits}
    file = deque(faits)

    while file:
        fait = dict(file.popleft())

        for regle in regles:
            variables = {}
            conditions_remplies = True

            # Une règle ne se déclenche que si chacune de ses prémisses
            # trouve un fait compatible; les variables sont liées au passage.
            for condition in regle["si"]:
                condition_trouvee = False
                for fait_connu_tuple in faits:
                    fait_connu = dict(fait_connu_tuple)
                    if correspond(fait_connu, condition, variables):
                        for cle, valeur in condition.items():
                            if isinstance(valeur, str) and valeur.startswith("$"):
                                variables[valeur] = fait_connu[cle]
                        condition_trouvee = True
                        break
                if not condition_trouvee:
                    conditions_remplies = False
                    break

            if conditions_remplies:
                conclusion = remplacer_variables(regle["alors"], variables)
                conclusion_tuple = tuple(sorted(conclusion.items()))
                if conclusion_tuple not in faits:
                    # Ajouter seulement les faits nouveaux garantit l'arrêt
                    # quand aucune règle ne produit plus de conclusion.
                    faits.add(conclusion_tuple)
                    file.append(conclusion_tuple)

    return [dict(fait) for fait in faits]


def main():
    base = charger_base()
    # Les informations numériques alimentent les règles de profil, tandis que
    # les symptômes sont convertis en faits distincts pour le patient.
    patient = input("Identifiant du patient : ")
    age = int(input("Âge : "))
    temperature = float(input("Température : "))
    duree = int(input("Durée des symptômes (en jours) : "))

    # afficher les symptômes possibles à l'utilisateur
    print("Symptômes possibles :")
    for symptome in base["symptomes"]:
        print(f"- {symptome}")
    
    symptomes = set(input("Symptômes : ").lower().split())
    symptomes_valides = set(base["symptomes"])

    # Seuls les termes du vocabulaire JSON deviennent des faits symptomatiques.
    # Un mot inconnu est ignoré plutôt que transmis aux règles.
    faits_initiaux = [
        {"patient": patient, "type": "symptome", "valeur": symptome}
        for symptome in symptomes & symptomes_valides
    ]
    faits_initiaux += [
        {"patient": patient, "type": "age", "valeur": age},
        {"patient": patient, "type": "temperature", "valeur": temperature},
        {"patient": patient, "type": "duree", "valeur": duree},
    ]
    # Les règles maladie et les règles d'alerte partagent le même moteur.
    regles = base["regles"] + base.get("regles_profil", [])
    faits = chainage_avant(faits_initiaux, regles)

    # Les règles manipulent des identifiants; l'utilisateur voit les noms lisibles.
    maladies = {
        maladie["id"]: maladie["nom"]
        for maladie in base["maladies"]
    }
    resultats = [
        maladies[fait["valeur"]]
        for fait in faits
        if fait["type"] == "maladie" and fait["valeur"] in maladies
    ]

    # Affichage des maladies déduites par le moteur.
    if resultats:
        print("Maladies possibles :")
        for maladie in resultats:
            print(f"- {maladie}")
    else:
        print("Aucune maladie trouvée.")

    alertes = [
        fait["valeur"]
        for fait in faits
        if fait["type"] == "alerte"
    ]
    for alerte in alertes:
        print(f"Alerte : {alerte.replace('_', ' ')}.")

    # Les urgences sont indépendantes des règles maladie: on consulte ici la
    # liste directe définie dans la base de connaissances.
    if symptomes & set(base["urgence"]):
        print("Consultez rapidement un médecin.")


if __name__ == "__main__":
    main()
