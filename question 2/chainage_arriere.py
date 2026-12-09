"""Moteur de chaînage arrière pour la base médicale."""

import json
from pathlib import Path


FICHIER_JSON = Path(__file__).parent / "data" / "medical_knowledge.json"


def charger_base():
    # Charger les données ici permet de garder le moteur réutilisable avec
    # n'importe quelle base ayant le même format.
    with FICHIER_JSON.open(encoding="utf-8") as fichier:
        return json.load(fichier)


def unifier(modele, fait, variables):
    """Associe un modèle de fait à un fait connu."""
    # Retourner None signale qu'un fait ne peut pas satisfaire ce modèle.
    variables = variables.copy()

    for cle, valeur in modele.items():
        valeur_connue = fait.get(cle)

        if isinstance(valeur, str) and valeur.startswith("$"):
            # Une variable déjà utilisée doit avoir la même valeur dans toute
            # la preuve, par exemple le même identifiant de patient.
            if valeur in variables and variables[valeur] != valeur_connue:
                return None
            variables[valeur] = valeur_connue
        elif isinstance(valeur, dict):
            # Les conditions numériques sont comparées aux bornes inclusives.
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
    # Transformer le modèle de conclusion en fait concret après l'unification.
    return {
        cle: (
            variables.get(valeur, valeur)
            if isinstance(valeur, str)
            else valeur
        )
        for cle, valeur in fait.items()
    }


def chainage_arriere(
    faits,
    regles,
    objectifs,
    critere="plus_de_premisses",
):
    """Cherche une preuve et choisit entre les règles candidates."""
    criteres_valides = {"plus_de_premisses", "faits_plus_recents"}
    if critere not in criteres_valides:
        raise ValueError(f"Critere de conflit inconnu : {critere}")

    def cle_fait(fait):
        return tuple(sorted((cle, repr(valeur)) for cle, valeur in fait.items()))

    # L'index d'insertion sert de date logique pour comparer la récence.
    # L'ordre de création sert à calculer la récence et la liste garde l'ordre
    # stable des faits disponibles pour les prochaines preuves.
    faits_disponibles = []
    ordre_faits = {}
    for fait in faits:
        fait_copie = dict(fait)
        cle = cle_fait(fait_copie)
        if cle not in ordre_faits:
            ordre_faits[cle] = len(ordre_faits)
            faits_disponibles.append(fait_copie)

    def prouver(objectif, variables, objectifs_en_cours, faits_courants, ordres):
        objectif = remplacer_variables(objectif, variables)
        cle_objectif = tuple(
            sorted((cle, repr(valeur)) for cle, valeur in objectif.items())
        )

        # Un objectif déjà présent est prouvé sans rechercher de règle.
        correspondances = []
        for fait in faits_courants:
            nouvelles_variables = unifier(objectif, fait, variables)
            if nouvelles_variables is not None:
                correspondances.append(
                    (ordres[cle_fait(fait)], nouvelles_variables)
                )

        if correspondances:
            # Un objectif déjà connu est prouvé par son occurrence la plus récente.
            recence, nouvelles_variables = max(correspondances, key=lambda item: item[0])
            return nouvelles_variables, faits_courants, ordres, recence

        # Empêcher qu'une suite de règles circulaires ne relance le même objectif.
        if cle_objectif in objectifs_en_cours:
            return None

        prochain_cycle = objectifs_en_cours | {cle_objectif}
        candidats = []
        # Seules les règles dont la conclusion correspond à l'objectif sont
        # évaluées; chaque prémisse est ensuite prouvée récursivement.
        for ordre_regle, regle in enumerate(regles):
            variables_regle = unifier(
                regle["alors"],
                objectif,
                variables,
            )
            if variables_regle is None:
                continue

            # Chaque essai garde ses déductions à part; une règle qui échoue
            # ne doit pas contaminer les faits utilisés par les autres essais.
            # Isoler chaque branche garantit qu'un essai échoué ne laisse pas
            # ses faits temporaires dans les autres candidats.
            faits_candidat = [dict(fait) for fait in faits_courants]
            ordres_candidat = dict(ordres)
            variables_finales = variables_regle
            recences_premisses = []
            conditions_prouvees = True

            for condition in regle["si"]:
                preuve = prouver(
                    condition,
                    variables_finales,
                    prochain_cycle,
                    faits_candidat,
                    ordres_candidat,
                )
                if preuve is None:
                    conditions_prouvees = False
                    break

                (
                    variables_finales,
                    faits_candidat,
                    ordres_candidat,
                    recence_premisse,
                ) = preuve
                recences_premisses.append(recence_premisse)

            if not conditions_prouvees:
                continue

            conclusion = remplacer_variables(
                regle["alors"],
                variables_finales,
            )
            cle_conclusion = cle_fait(conclusion)
            if cle_conclusion not in ordres_candidat:
                ordres_candidat[cle_conclusion] = len(ordres_candidat)
                faits_candidat.append(conclusion)

            candidats.append(
                {
                    "ordre": ordre_regle,
                    "regle": regle,
                    "variables": variables_finales,
                    "faits": faits_candidat,
                    "ordres": ordres_candidat,
                    "recence_premisses": max(recences_premisses, default=-1),
                    "recence_conclusion": ordres_candidat[cle_conclusion],
                }
            )

        if not candidats:
            return None

        def score(candidat):
            # Le nombre de prémisses ou la récence maximale détermine la
            # priorité; l'ordre d'origine départage les égalités.
            if critere == "plus_de_premisses":
                valeur = len(candidat["regle"]["si"])
            else:
                # Les prémisses peuvent être connues ou prouvées récursivement.
                valeur = candidat["recence_premisses"]
            return valeur, -candidat["ordre"]

        # Seule la branche gagnante est conservée comme preuve de l'objectif.
        choisie = max(candidats, key=score)
        return (
            choisie["variables"],
            choisie["faits"],
            choisie["ordres"],
            choisie["recence_conclusion"],
        )
    # Chaque objectif est prouvé indépendamment; les faits déduits sont cumulés.
    for objectif in objectifs:
        preuve = prouver( 
            objectif,
            {},
            set(), 
            faits_disponibles,
            ordre_faits,
        )
        if preuve is not None:
            _, faits_disponibles, ordre_faits, _ = preuve

    return faits_disponibles


def choisir_critere():
    # Centraliser la validation évite de transmettre un critère inconnu au moteur.
    print("Critère de résolution des conflits :")
    print("1 - règle avec le plus de prémisses")
    print("2 - règle utilisant les faits les plus récents")
    choix = input("Votre choix (1 ou 2) : ").strip()
    criteres = {"1": "plus_de_premisses", "2": "faits_plus_recents"}
    if choix not in criteres:
        raise ValueError("Choix invalide : entrez 1 ou 2.")
    return criteres[choix]


def main():
    base = charger_base()
    # Former les faits initiaux à partir des réponses du patient.
    patient = input("Identifiant du patient : ")
    age = int(input("Âge : "))
    temperature = float(input("Température : "))
    duree = int(input("Durée des symptômes (en jours) : "))

    print("Symptômes possibles :")
    for symptome in base["symptomes"]:
        print(f"- {symptome}")

    symptomes_saisis = input("Symptômes : ").lower().split()
    symptomes = set(symptomes_saisis)
    symptomes_valides = set(base["symptomes"])
    faits_initiaux = [
        {"patient": patient, "type": "symptome", "valeur": symptome}
        for symptome in dict.fromkeys(symptomes_saisis)
        if symptome in symptomes_valides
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
    # Le programme vérifie automatiquement les conclusions de toutes les règles.
    objectifs = [
        {
            "patient": patient,
            "type": regle["alors"]["type"],
            "valeur": regle["alors"]["valeur"],
        }
        for regle in regles
    ]
    critere = choisir_critere()
    faits = chainage_arriere(faits_initiaux, regles, objectifs, critere)

    maladies = {
        maladie["id"]: maladie["nom"]
        for maladie in base["maladies"]
    }
    # Ne présenter que les faits maladie qui correspondent à un identifiant connu.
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

    if symptomes & set(base["urgence"]):
        print("Consultez rapidement un médecin.")


if __name__ == "__main__":
    main()
