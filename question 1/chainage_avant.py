"""Moteur de chaînage avant en largeur."""

import json
from collections import deque
from pathlib import Path


FICHIER_JSON = Path(__file__).parent / "data" / "medical_knowledge.json"


def charger_base():
    # La base contient les symptômes, les maladies et les règles.
    with FICHIER_JSON.open(encoding="utf-8") as fichier:
        return json.load(fichier)


def remplacer_variables(fait, variables):
    return {
        cle: variables.get(valeur, valeur)
        for cle, valeur in fait.items()
    }


def correspond(fait, condition, variables):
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
    # La file contient les faits à examiner, niveau par niveau.
    faits = {tuple(sorted(fait.items())) for fait in faits}
    file = deque(faits)

    while file:
        fait = dict(file.popleft())

        for regle in regles:
            variables = {}
            conditions_remplies = True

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
                    faits.add(conclusion_tuple)
                    file.append(conclusion_tuple)

    return [dict(fait) for fait in faits]


def main():
    base = charger_base()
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

    # On ignore les mots qui ne correspondent pas à un symptôme connu.
    faits_initiaux = [
        {"patient": patient, "type": "symptome", "valeur": symptome}
        for symptome in symptomes & symptomes_valides
    ]
    faits_initiaux += [
        {"patient": patient, "type": "age", "valeur": age},
        {"patient": patient, "type": "temperature", "valeur": temperature},
        {"patient": patient, "type": "duree", "valeur": duree},
    ]
    regles = base["regles"] + base.get("regles_profil", [])
    faits = chainage_avant(faits_initiaux, regles)

    # On associe l'identifiant d'une maladie à son nom lisible.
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

    # Un symptôme urgent déclenche un message spécifique.
    if symptomes & set(base["urgence"]):
        print("Consultez rapidement un médecin.")


if __name__ == "__main__":
    main()
