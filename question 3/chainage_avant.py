"""Moteur de chaînage avant en largeur."""

from pathlib import Path

from coherence import BaseIncoherenteError, charger_base_coherente


FICHIER_JSON = Path(__file__).parent / "data" / "medical_knowledge.json"


def charger_base():
    # La base n'est renvoyée au moteur que si ses structures et références
    # passent les contrôles de cohérence de Q3.
    return charger_base_coherente(FICHIER_JSON)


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


def trouver_candidat(regle, faits_ordonnes):
    variables = {}
    faits_premisses = []
    # La récence repose sur l'ordre interne des faits, pas sur leur date réelle.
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
                # Réutiliser les variables liées garantit que les prémisses
                # d'une règle concernent la même personne.
                for cle, valeur in condition.items():
                    if isinstance(valeur, str) and valeur.startswith("$"):
                        variables[valeur] = fait[cle]
                fait_trouve = fait_tuple
                break

        # Une règle n'est candidate que si toutes ses prémisses sont satisfaites.
        if fait_trouve is None:
            return None
        faits_premisses.append(fait_trouve)

    conclusion = remplacer_variables(regle["alors"], variables)
    return faits_premisses, conclusion


def chainage_avant(faits, regles, critere="plus_de_premisses"):
    criteres_valides = {"plus_de_premisses", "faits_plus_recents"}
    if critere not in criteres_valides:
        raise ValueError(f"Critere de conflit inconnu : {critere}")

    # Enregistrer un index d'insertion pour chaque fait unique afin de calculer
    # le critère de récence et d'empêcher les conclusions en double.
    faits_ordonnes = {}
    for fait in faits:
        fait_tuple = tuple(sorted(fait.items()))
        if fait_tuple not in faits_ordonnes:
            faits_ordonnes[fait_tuple] = len(faits_ordonnes)

    while True:
        conflit = []

        # Construire le conflit du tour à partir des règles applicables.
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
            # Une égalité est départagée ci-dessous par l'ordre de la règle dans
            # le JSON, ce qui rend le résultat déterministe.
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

        # Déclencher une seule règle à la fois, puis recalculer les candidats
        # avec les faits nouvellement ajoutés.
        choisie = max(conflit, key=score)
        faits_ordonnes[choisie["conclusion_tuple"]] = len(faits_ordonnes)

    return [dict(fait) for fait in faits_ordonnes]


def main():
    try:
        base = charger_base()
    except BaseIncoherenteError as erreur:
        # Ne pas lancer l'inférence sur une base invalide.
        print(erreur)
        raise SystemExit(1) from erreur
    # Les réponses sont converties en faits initiaux avant le chaînage.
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
    # Filtrer les symptômes pour respecter le vocabulaire défini dans le JSON.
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

    # La valeur choisie est passée au moteur après validation du menu.
    faits = chainage_avant(faits_initiaux, regles, criteres[choix])

    # On associe l'identifiant d'une maladie à son nom lisible.
    maladies = {
        maladie["id"]: maladie["nom"]
        for maladie in base["maladies"]
    }
    # Les identifiants internes sont traduits en libellés lisibles.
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
