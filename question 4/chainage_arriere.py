"""Moteur de chaînage arrière pour la base médicale."""

from pathlib import Path

from coherence import BaseIncoherenteError, charger_base_coherente
from explanations import ajouter_trace, ajouter_trace_urgence, demander_explications


FICHIER_JSON = Path(__file__).parent / "data" / "medical_knowledge.json"


def charger_base():
    # Réutiliser le validateur de Q3 avant de démarrer la recherche de preuves.
    return charger_base_coherente(FICHIER_JSON)


def unifier(modele, fait, variables):
    """Associe un modèle de fait à un fait connu."""
    # Chaque tentative d'unification travaille sur une copie de l'environnement
    # de variables pour isoler les différentes branches de recherche.
    variables = variables.copy()

    for cle, valeur in modele.items():
        valeur_connue = fait.get(cle)

        if isinstance(valeur, str) and valeur.startswith("$"):
            # Une variable déjà liée ne peut pas prendre une seconde valeur.
            if valeur in variables and variables[valeur] != valeur_connue:
                return None
            variables[valeur] = valeur_connue
        elif isinstance(valeur, dict):
            # Vérifier les bornes numériques de la prémisse sur le fait candidat.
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
    # Construire un fait concret à partir du modèle et des variables prouvées.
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
    traces=None,
):
    """Cherche une preuve et choisit entre les règles candidates."""
    criteres_valides = {"plus_de_premisses", "faits_plus_recents"}
    if critere not in criteres_valides:
        raise ValueError(f"Critere de conflit inconnu : {critere}")

    def cle_fait(fait):
        return tuple(sorted((cle, repr(valeur)) for cle, valeur in fait.items()))

    # L'index d'insertion sert de date logique pour comparer la récence.
    # Attribuer à chaque fait un rang d'insertion: la récence est un ordre
    # interne à cette exécution, et non une date réelle.
    faits_disponibles = []
    ordre_faits = {}
    for fait in faits:
        fait_copie = dict(fait)
        cle = cle_fait(fait_copie)
        if cle not in ordre_faits:
            ordre_faits[cle] = len(ordre_faits)
            faits_disponibles.append(fait_copie)

    def prouver(
        objectif,
        variables,
        objectifs_en_cours,
        faits_courants,
        ordres,
        traces_courantes,
    ):
        objectif = remplacer_variables(objectif, variables)
        cle_objectif = tuple(
            sorted((cle, repr(valeur)) for cle, valeur in objectif.items())
        )

        # Essayer d'abord une preuve directe à partir des faits de cette branche.
        correspondances = []
        for fait in faits_courants:
            nouvelles_variables = unifier(objectif, fait, variables)
            if nouvelles_variables is not None:
                correspondances.append(
                    (ordres[cle_fait(fait)], nouvelles_variables, dict(fait))
                )

        if correspondances:
            # Un objectif déjà connu est prouvé par son occurrence la plus récente.
            recence, nouvelles_variables, fait_correspondant = max(
                correspondances,
                key=lambda item: item[0],
            )
            return (
                nouvelles_variables,
                faits_courants,
                ordres,
                recence,
                traces_courantes,
                fait_correspondant,
            )

        # Un objectif déjà présent dans la branche indique un cycle de règles.
        if cle_objectif in objectifs_en_cours:
            return None

        prochain_cycle = objectifs_en_cours | {cle_objectif}
        # Examiner uniquement les règles dont la conclusion peut satisfaire
        # l'objectif, puis tenter de prouver chacune de leurs prémisses.
        candidats = []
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
            # Isoler faits, rangs et traces pour que l'échec d'une règle ne laisse
            # pas de changements visibles aux autres branches candidates.
            faits_candidat = [dict(fait) for fait in faits_courants]
            ordres_candidat = dict(ordres)
            traces_candidat = list(traces_courantes)
            variables_finales = variables_regle
            recences_premisses = []
            faits_premisses = []
            conditions_prouvees = True

            # Les prémisses sont des sous-objectifs; les preuves obtenues dans
            # cette branche enrichissent seulement ses copies locales.
            for condition in regle["si"]:
                preuve = prouver(
                    condition,
                    variables_finales,
                    prochain_cycle,
                    faits_candidat,
                    ordres_candidat,
                    traces_candidat,
                )
                if preuve is None:
                    conditions_prouvees = False
                    break

                (
                    variables_finales,
                    faits_candidat,
                    ordres_candidat,
                    recence_premisse,
                    traces_candidat,
                    fait_premisse,
                ) = preuve
                recences_premisses.append(recence_premisse)
                faits_premisses.append(fait_premisse)

            if not conditions_prouvees:
                continue

            # Toutes les prémisses sont prouvées: la conclusion devient un fait
            # et sa règle peut être ajoutée à la trace de cette branche.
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
                    "traces": traces_candidat,
                    "premisses": faits_premisses,
                    "conclusion": conclusion,
                    "recence_premisses": max(recences_premisses, default=-1),
                    "recence_conclusion": ordres_candidat[cle_conclusion],
                }
            )

        if not candidats:
            return None

        def score(candidat):
            # Le critère sélectionne une preuve parmi les candidates; l'ordre
            # source des règles départage les scores identiques.
            if critere == "plus_de_premisses":
                valeur = len(candidat["regle"]["si"])
            else:
                # Les prémisses peuvent être connues ou prouvées récursivement.
                valeur = candidat["recence_premisses"]
            return valeur, -candidat["ordre"]

        # Ne valider que la branche retenue: ses faits et sa trace sont renvoyés.
        choisie = max(candidats, key=score)
        conflits_traces = [
            {
                "regle_id": candidat["regle"]["id"],
                "score": score(candidat)[0],
                "selectionnee": candidat is choisie,
            }
            for candidat in candidats
        ]
        ajouter_trace(
            choisie["traces"],
            choisie["regle"],
            choisie["premisses"],
            choisie["conclusion"],
            "chainage arriere",
            critere,
            conflit=conflits_traces,
        )
        return (
            choisie["variables"],
            choisie["faits"],
            choisie["ordres"],
            choisie["recence_conclusion"],
            choisie["traces"],
            choisie["conclusion"],
        )

    # Accumuler les traces des preuves finalement retenues pour les objectifs.
    traces_disponibles = []
    for objectif in objectifs:
        preuve = prouver(
            objectif,
            {},
            set(),
            faits_disponibles,
            ordre_faits,
            traces_disponibles,
        )
        if preuve is not None:
            (
                _,
                faits_disponibles,
                ordre_faits,
                _,
                traces_disponibles,
                _,
            ) = preuve

    if traces is not None:
        traces.extend(traces_disponibles)

    return faits_disponibles


def choisir_critere():
    # Transformer le choix utilisateur en l'une des deux valeurs acceptées.
    print("Critère de résolution des conflits :")
    print("1 - règle avec le plus de prémisses")
    print("2 - règle utilisant les faits les plus récents")
    choix = input("Votre choix (1 ou 2) : ").strip()
    criteres = {"1": "plus_de_premisses", "2": "faits_plus_recents"}
    if choix not in criteres:
        raise ValueError("Choix invalide : entrez 1 ou 2.")
    return criteres[choix]


def main():
    try:
        base = charger_base()
    except BaseIncoherenteError as erreur:
        # Ne jamais poursuivre avec une base que le validateur a rejetée.
        print(erreur)
        raise SystemExit(1) from erreur
    # Préparer les faits de départ à partir des données patient.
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
    # Dans l'interface, le moteur essaie les conclusions de toutes les règles.
    objectifs = [
        {
            "patient": patient,
            "type": regle["alors"]["type"],
            "valeur": regle["alors"]["valeur"],
        }
        for regle in regles
    ]
    critere = choisir_critere()
    traces = []
    # Le moteur renvoie les faits prouvés et remplit simultanément leurs traces.
    faits = chainage_arriere(
        faits_initiaux,
        regles,
        objectifs,
        critere,
        traces,
    )

    maladies = {
        maladie["id"]: maladie["nom"]
        for maladie in base["maladies"]
    }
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

    # Tracer séparément les urgences déclenchées directement par les symptômes.
    symptomes_urgents = symptomes & set(base["urgence"])
    if symptomes_urgents:
        print("Consultez rapidement un médecin.")
        ajouter_trace_urgence(traces, patient, symptomes_urgents)

    demander_explications(
        traces,
        regles,
        faits,
        resultats,
        maladies,
    )


if __name__ == "__main__":
    main()
