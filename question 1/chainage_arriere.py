"""Moteur de chaînage arrière pour la base médicale."""

import json
from pathlib import Path


FICHIER_JSON = Path(__file__).parent / "data" / "medical_knowledge.json"


def charger_base():
    # Charger les connaissances séparément du moteur permet de faire évoluer
    # les données JSON sans modifier l'algorithme d'inférence.
    with FICHIER_JSON.open(encoding="utf-8") as fichier:
        return json.load(fichier)


def unifier(modele, fait, variables):
    """Associe un modèle de fait à un fait connu."""
    # None indique que le fait ne peut pas satisfaire le modèle.
    # La copie évite qu'un essai de preuve modifie les variables de son appelant.
    variables = variables.copy()

    for cle, valeur in modele.items():
        valeur_connue = fait.get(cle)

        if isinstance(valeur, str) and valeur.startswith("$"):
            # Une variable déjà liée doit garder la même valeur dans toutes
            # les prémisses (notamment le même identifiant de patient).
            if valeur in variables and variables[valeur] != valeur_connue:
                return None
            variables[valeur] = valeur_connue
        elif isinstance(valeur, dict):
            # Une condition numérique peut imposer une borne minimale ou maximale.
            if not isinstance(valeur_connue, (int, float)):
                return None
            if (
                "minimum" in valeur
                and valeur_connue < valeur["minimum"]
            ):
                return None
            if (
                "maximum" in valeur
                and valeur_connue > valeur["maximum"]
            ):
                return None
        elif valeur_connue != valeur:
            return None

    return variables


def remplacer_variables(fait, variables):
    # Instancier la conclusion avec les variables trouvées pendant la preuve.
    return {
        cle: (
            variables.get(valeur, valeur)
            if isinstance(valeur, str)
            else valeur
        )
        for cle, valeur in fait.items()
    }


def chainage_arriere(faits, regles, objectifs):
    """Cherche récursivement une preuve pour chaque objectif."""
    faits_connus = [dict(fait) for fait in faits]
    faits_deduits = []

    def prouver(objectif, variables, objectifs_en_cours):
        objectif = remplacer_variables(objectif, variables)
        cle_objectif = tuple(
            sorted((cle, repr(valeur)) for cle, valeur in objectif.items())
        )

        # Une règle cyclique ne doit pas provoquer une récursion infinie.
        if cle_objectif in objectifs_en_cours:
            return None

        # Une preuve directe dans la mémoire évite de chercher une règle.
        for fait in faits_connus + faits_deduits:
            nouvelles_variables = unifier(objectif, fait, variables)
            if nouvelles_variables is not None:
                return nouvelles_variables

        prochain_cycle = objectifs_en_cours | {cle_objectif}
        # Ne considérer que les règles capables de produire l'objectif demandé.
        for regle in regles:
            variables_regle = unifier(
                regle["alors"],
                objectif,
                variables,
            )
            if variables_regle is None:
                continue

            variables_finales = variables_regle
            conditions_remplies = True
            # Chaque prémisse devient à son tour un sous-objectif à prouver.
            for condition in regle["si"]:
                variables_finales = prouver(
                    condition,
                    variables_finales,
                    prochain_cycle,
                )
                if variables_finales is None:
                    conditions_remplies = False
                    break

            if conditions_remplies:
                conclusion = remplacer_variables(
                    regle["alors"],
                    variables_finales,
                )
                if conclusion not in faits_deduits:
                    # Mémoriser la conclusion prouvée pour les objectifs suivants.
                    faits_deduits.append(conclusion)
                return variables_finales

        return None

    for objectif in objectifs:
        prouver(objectif, {}, set())

    return faits_connus + faits_deduits


def main():
    base = charger_base()
    # Les réponses deviennent des faits de départ auxquels le moteur cherchera
    # à rattacher les conclusions possibles.
    patient = input("Identifiant du patient : ")
    age = int(input("Âge : "))
    temperature = float(input("Température : "))
    duree = int(input("Durée des symptômes (en jours) : "))

    print("Symptômes possibles :")
    for symptome in base["symptomes"]:
        print(f"- {symptome}")

    symptomes = set(input("Symptômes : ").lower().split())
    symptomes_valides = set(base["symptomes"])
    # Les symptômes inconnus du vocabulaire ne sont pas inclus dans les faits.
    faits_initiaux = [
        {"patient": patient, "type": "symptome", "valeur": symptome}
        for symptome in symptomes & symptomes_valides
    ]
    faits_initiaux.extend(
        [
            {"patient": patient, "type": "age", "valeur": age},
            {
                "patient": patient,
                "type": "temperature",
                "valeur": temperature,
            },
            {"patient": patient, "type": "duree", "valeur": duree},
        ]
    )

    regles = base["regles"] + base.get("regles_profil", [])
    # L'interface demande au moteur de vérifier toutes les conclusions possibles.
    objectifs = [
        {
            "patient": patient,
            "type": regle["alors"]["type"],
            "valeur": regle["alors"]["valeur"],
        }
        for regle in regles
    ]
    faits = chainage_arriere(faits_initiaux, regles, objectifs)

    maladies = {
        maladie["id"]: maladie["nom"]
        for maladie in base["maladies"]
    }
    # Convertir les identifiants de maladie en libellés destinés à l'affichage.
    resultats = {
        maladies[fait["valeur"]]
        for fait in faits
        if fait.get("type") == "maladie"
        and fait.get("valeur") in maladies
    }

    if resultats:
        print("Maladies possibles :")
        for maladie in sorted(resultats):
            print(f"- {maladie}")
    else:
        print("Aucune maladie trouvée.")

    for fait in faits:
        if fait.get("type") == "alerte":
            print(f"Alerte : {fait['valeur'].replace('_', ' ')}.")

    # Les urgences sont évaluées en parallèle de la preuve des règles.
    if symptomes & set(base["urgence"]):
        print("Consultez rapidement un médecin.")


if __name__ == "__main__":
    main()
