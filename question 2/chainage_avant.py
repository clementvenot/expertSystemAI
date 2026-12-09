"""Moteur de chaînage avant en largeur."""

import json
from pathlib import Path


FICHIER_JSON = Path(__file__).parent / "data" / "medical_knowledge.json"


def charger_base():
    # La base contient les symptômes, les maladies et les règles.
    # La base JSON reste indépendante du moteur et propre à cette question.
    with FICHIER_JSON.open(encoding="utf-8") as fichier:
        return json.load(fichier)


def remplacer_variables(fait, variables):
    return {
        cle: variables.get(valeur, valeur)
        for cle, valeur in fait.items()
    }


def correspond(fait, condition, variables):
    # Comparer tous les champs d'une condition, y compris les variables
    # partagées entre patients et les intervalles numériques.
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


def trouver_candidat(regle, faits_ordonnes):
    variables = {}
    faits_premisses = []
    # Le critère de récence cherche d'abord les faits ajoutés le plus récemment.
    faits_recents = sorted(
        faits_ordonnes,
        key=faits_ordonnes.get,
        reverse=True,
    )

    for condition in regle["si"]:
        fait_trouve = None
        for fait_tuple in faits_recents:
            fait = dict(fait_tuple)
            if correspond(fait, condition, variables):
                # Conserver les liens de variables trouvés pour les conditions
                # suivantes; une règle doit parler du même patient.
                for cle, valeur in condition.items():
                    if isinstance(valeur, str) and valeur.startswith("$"):
                        variables[valeur] = fait[cle]
                fait_trouve = fait_tuple
                break

        # Une seule prémisse manquante suffit à rendre la règle inapplicable.
        if fait_trouve is None:
            return None
        faits_premisses.append(fait_trouve)

    conclusion = remplacer_variables(regle["alors"], variables)
    return faits_premisses, conclusion


def chainage_avant(faits, regles, critere="plus_de_premisses"):
    criteres_valides = {"plus_de_premisses", "faits_plus_recents"}
    if critere not in criteres_valides:
        raise ValueError(f"Critere de conflit inconnu : {critere}")

    # L'index attribué à chaque fait sert de date logique pour le critère
    # "faits les plus récents"; il n'est pas une heure réelle.
    faits_ordonnes = {}
    for fait in faits:
        fait_tuple = tuple(sorted(fait.items()))
        if fait_tuple not in faits_ordonnes:
            faits_ordonnes[fait_tuple] = len(faits_ordonnes)

    while True:
        conflit = []

        # Le conflit contient uniquement les règles applicables qui ajouteraient
        # une conclusion encore absente de la mémoire.
        for ordre_regle, regle in enumerate(regles):
            resultat = trouver_candidat(regle, faits_ordonnes)
            if resultat is None:
                continue

            faits_premisses, conclusion = resultat
            conclusion_tuple = tuple(sorted(conclusion.items()))
            if conclusion_tuple in faits_ordonnes:
                continue

            conflit.append({
                "ordre": ordre_regle,
                "regle": regle,
                "faits_premisses": faits_premisses,
                "conclusion_tuple": conclusion_tuple,
            })

        if not conflit:
            break

        def score(candidat):
            # Un critère compare le nombre de conditions; l'autre l'ordre du
            # fait le plus récent parmi les prémisses retenues.
            if critere == "plus_de_premisses":
                valeur = len(candidat["regle"]["si"])
            else:
                valeur = max(
                    (
                        faits_ordonnes[fait]
                        for fait in candidat["faits_premisses"]
                    ),
                    default=-1,
                )
            # En cas d'egalite, garder l'ordre original des regles.
            return valeur, -candidat["ordre"]

        # Un seul candidat est déclenché par tour; les règles restantes seront
        # réévaluées avec la nouvelle mémoire à l'itération suivante.
        choisie = max(conflit, key=score)
        faits_ordonnes[choisie["conclusion_tuple"]] = len(faits_ordonnes)

    return [dict(fait) for fait in faits_ordonnes]


def main():
    base = charger_base()
    # Les valeurs numériques alimentent les règles de profil, même si aucun
    # symptôme ne permet à lui seul de déclencher une alerte.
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

    # Seuls les symptômes du vocabulaire de la base deviennent des faits.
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
    print("Critère de résolution des conflits :")
    print("1 - règle avec le plus de prémisses")
    print("2 - règle utilisant les faits les plus récents")
    # Le choix affiché à l'utilisateur est converti en nom de critère interne.
    choix = input("Votre choix (1 ou 2) : ").strip()
    criteres = {"1": "plus_de_premisses", "2": "faits_plus_recents"}
    if choix not in criteres:
        raise ValueError("Choix invalide : entrez 1 ou 2.")

    faits = chainage_avant(faits_initiaux, regles, criteres[choix])

    # On associe l'identifiant d'une maladie à son nom lisible.
    maladies = {
        maladie["id"]: maladie["nom"]
        for maladie in base["maladies"]
    }
    # Le moteur conserve les identifiants; l'interface affiche les noms.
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
