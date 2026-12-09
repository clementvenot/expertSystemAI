"""Moteur de chaînage avant en largeur."""

from pathlib import Path

from coherence import BaseIncoherenteError, charger_base_coherente
from explanations import (
    ajouter_trace,
    ajouter_trace_urgence,
    demander_explications,
)


FICHIER_JSON = Path(__file__).parent / "data" / "medical_knowledge.json"


def charger_base():
    # La validation Q3 est conservée: aucune règle Q4 n'est exécutée si le JSON
    # est mal formé ou si ses références ne concordent pas.
    return charger_base_coherente(FICHIER_JSON)


def remplacer_variables(fait, variables):
    # Remplacer les variables liées par les valeurs concrètes du patient.
    return {
        cle: variables.get(valeur, valeur)
        for cle, valeur in fait.items()
    }


def correspond(fait, condition, variables):
    # Une condition correspond si tous ses champs sont satisfaits. Les chaînes
    # "$..." unifient les variables; les dictionnaires imposent des bornes.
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
    # Chercher les faits les plus récents en premier, notamment pour le critère
    # de conflit "faits_plus_recents".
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
                # Garder les variables trouvées pour que toutes les prémisses
                # de la règle décrivent le même patient.
                for cle, valeur in condition.items():
                    if isinstance(valeur, str) and valeur.startswith("$"):
                        variables[valeur] = fait[cle]
                fait_trouve = fait_tuple
                break

        # Si une condition échoue, la règle entière ne peut pas se déclencher.
        if fait_trouve is None:
            return None
        faits_premisses.append(fait_trouve)

    conclusion = remplacer_variables(regle["alors"], variables)
    return faits_premisses, conclusion


def chainage_avant(
    faits,
    regles,
    critere="plus_de_premisses",
    traces=None,
    paquet=None,
):
    criteres_valides = {"plus_de_premisses", "faits_plus_recents"}
    if critere not in criteres_valides:
        raise ValueError(f"Critere de conflit inconnu : {critere}")

    # L'index d'insertion matérialise la récence logique des faits et permet
    # d'éviter de produire plusieurs fois une conclusion identique.
    faits_ordonnes = {}
    for fait in faits:
        fait_tuple = tuple(sorted(fait.items()))
        if fait_tuple not in faits_ordonnes:
            faits_ordonnes[fait_tuple] = len(faits_ordonnes)

    while True:
        conflit = []

        # Réévaluer toutes les règles à chaque tour, car une nouvelle conclusion
        # peut rendre d'autres règles applicables.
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
            # La priorité choisit une règle; en cas de score égal, l'ordre dans
            # la base fournit un départage déterministe.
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

        # Tracer le conflit complet avant de mémoriser la conclusion sélectionnée.
        choisie = max(conflit, key=score)
        conflits_traces = [
            {
                "regle_id": candidat["regle"]["id"],
                "score": score(candidat)[0],
                "selectionnee": candidat is choisie,
            }
            for candidat in conflit
        ]
        ajouter_trace(
            traces,
            choisie["regle"],
            [dict(fait) for fait in choisie["faits_premisses"]],
            dict(choisie["conclusion_tuple"]),
            "chainage avant",
            critere,
            paquet,
            conflits_traces,
        )
        faits_ordonnes[choisie["conclusion_tuple"]] = len(faits_ordonnes)

    return [dict(fait) for fait in faits_ordonnes]


def main():
    try:
        base = charger_base()
    except BaseIncoherenteError as erreur:
        # Une erreur de cohérence est affichée et arrête l'exécution avant toute
        # saisie ou inférence.
        print(erreur)
        raise SystemExit(1) from erreur
    # Les réponses deviennent les faits initiaux de l'exécution.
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
    print("Critère de résolution des conflits :")
    print("1 - règle avec le plus de prémisses")
    print("2 - règle utilisant les faits les plus récents")
    choix = input("Votre choix (1 ou 2) : ").strip()
    criteres = {"1": "plus_de_premisses", "2": "faits_plus_recents"}
    if choix not in criteres:
        raise ValueError("Choix invalide : entrez 1 ou 2.")

    traces = []
    # La liste traces est remplie en même temps que les nouvelles conclusions.
    faits = chainage_avant(faits_initiaux, regles, criteres[choix], traces)

    # On associe l'identifiant d'une maladie à son nom lisible.
    maladies = {
        maladie["id"]: maladie["nom"]
        for maladie in base["maladies"]
    }
    # Convertir les identifiants de maladie en libellés lisibles.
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
    # Une urgence vient d'une liste dédiée, pas nécessairement d'une règle.
    symptomes_urgents = symptomes & set(base["urgence"])
    if symptomes_urgents:
        print("Consultez rapidement un médecin.")
        ajouter_trace_urgence(traces, patient, symptomes_urgents)

    demander_explications(
        traces,
        regles,
        faits,
        set(resultats),
        maladies,
    )


if __name__ == "__main__":
    main()
