"""Formatage des traces d'inférence et diagnostic des règles non satisfaites."""

from typing import Any


Trace = dict[str, Any]

LIBELLES_TYPES = {
    "symptome": "symptôme",
    "maladie": "maladie",
    "alerte": "alerte",
    "age": "âge",
    "temperature": "température",
    "duree": "durée",
    "message": "message",
}
LIBELLES_CRITERES = {
    "plus_de_premisses": "règle avec le plus de prémisses",
    "faits_plus_recents": "règle utilisant les faits les plus récents",
}


def ajouter_trace(
    traces: list[Trace] | None,
    regle: dict[str, Any],
    premisses: list[dict[str, Any]],
    conclusion: dict[str, Any],
    strategie: str,
    critere: str | None = None,
    paquet: str | None = None,
    conflit: list[dict[str, Any]] | None = None,
) -> None:
    # Les moteurs peuvent désactiver la traçabilité en passant None; cela évite
    # de construire des explications lorsqu'elles ne sont pas demandées.
    if traces is None:
        return

    # Copier les faits empêche que les modifications ultérieures du moteur
    # altèrent rétroactivement une explication déjà enregistrée.
    trace = {
        "regle_id": regle["id"],
        "explication": regle["explication"],
        "premisses": [dict(fait) for fait in premisses],
        "conclusion": dict(conclusion),
        "strategie": strategie,
    }
    if critere is not None:
        trace["critere"] = critere
    if paquet is not None:
        trace["paquet"] = paquet
    if conflit is not None:
        trace["conflit"] = conflit
    traces.append(trace)


def ajouter_trace_urgence(
    traces: list[Trace],
    patient: str,
    symptomes_urgents: set[str],
) -> None:
    # Une urgence provient de la liste dédiée, pas d'une règle de maladie;
    # elle reçoit donc une explication explicite de vérification directe.
    for symptome in sorted(symptomes_urgents):
        traces.append(
            {
                "regle_id": "urgence_directe",
                "explication": (
                    "Ce symptôme est inscrit dans la liste des urgences de la base."
                ),
                "premisses": [
                    {
                        "patient": patient,
                        "type": "symptome",
                        "valeur": symptome,
                    }
                ],
                "conclusion": {
                    "patient": patient,
                    "type": "message",
                    "valeur": "Consultez rapidement un médecin.",
                },
                "strategie": "vérification directe",
            }
        )


def _libelle_fait(
    fait: dict[str, Any],
    noms_maladies: dict[str, str],
) -> str:
    # Remplacer les identifiants techniques par des libellés compréhensibles.
    type_fait = fait.get("type", "fait")
    valeur = fait.get("valeur", "?")
    if type_fait == "maladie":
        valeur = noms_maladies.get(valeur, valeur)
    elif isinstance(valeur, str):
        valeur = valeur.replace("_", " ")
    libelle = LIBELLES_TYPES.get(type_fait, type_fait)
    return f"{libelle} : {valeur}"


def _libelle_condition(condition: dict[str, Any]) -> str:
    # Formater notamment les comparaisons numériques avec leurs unités.
    type_fait = condition.get("type", "fait")
    valeur = condition.get("valeur", "?")
    libelle = LIBELLES_TYPES.get(type_fait, type_fait)

    if isinstance(valeur, dict):
        unites = {"age": " ans", "temperature": " °C", "duree": " jours"}
        morceaux = []
        if "minimum" in valeur:
            morceaux.append(f">= {valeur['minimum']}{unites.get(type_fait, '')}")
        if "maximum" in valeur:
            morceaux.append(f"<= {valeur['maximum']}{unites.get(type_fait, '')}")
        return f"{libelle} {' et '.join(morceaux)}"

    if isinstance(valeur, str):
        valeur = valeur.replace("_", " ")
    return f"{libelle} : {valeur}"


def _correspond(
    fait: dict[str, Any],
    condition: dict[str, Any],
    variables: dict[str, Any],
) -> bool:
    # Réutiliser la logique d'unification pour expliquer quelles prémisses
    # manquent; les variables imposent toujours la cohérence du patient.
    for cle, valeur in condition.items():
        valeur_fait = fait.get(cle)
        if isinstance(valeur, str) and valeur.startswith("$"):
            if valeur in variables and variables[valeur] != valeur_fait:
                return False
            variables[valeur] = valeur_fait
        elif isinstance(valeur, dict):
            if not isinstance(valeur_fait, (int, float)):
                return False
            if "minimum" in valeur and valeur_fait < valeur["minimum"]:
                return False
            if "maximum" in valeur and valeur_fait > valeur["maximum"]:
                return False
        elif valeur_fait != valeur:
            return False
    return True


def _premisses_manquantes(
    regle: dict[str, Any],
    faits: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    variables: dict[str, Any] = {}
    manquantes = []
    for condition in regle["si"]:
        condition_trouvee = False
        for fait in faits:
            # Une tentative infructueuse ne doit pas laisser de variable liée
            # pour le fait suivant.
            variables_essai = variables.copy()
            if _correspond(fait, condition, variables_essai):
                variables = variables_essai
                condition_trouvee = True
                break
        if not condition_trouvee:
            manquantes.append(condition)
    return manquantes


def afficher_premisses_manquantes(
    regles: list[dict[str, Any]],
    faits: list[dict[str, Any]],
    noms_maladies: dict[str, str],
) -> None:
    # Ce diagnostic est limité aux règles maladie: l'absence de conclusion
    # n'indique pas que la maladie est impossible.
    regles_maladie = [
        regle
        for regle in regles
        if regle["alors"]["type"] == "maladie"
    ]
    if not regles_maladie:
        return

    print("Aucune maladie n'a été déduite. Prémisses manquantes par règle :")
    for regle in regles_maladie:
        manquantes = _premisses_manquantes(regle, faits)
        if manquantes:
            details = ", ".join(_libelle_condition(item) for item in manquantes)
            maladie = noms_maladies.get(
                regle["alors"]["valeur"],
                regle["alors"]["valeur"],
            )
            print(f"- {maladie} ({regle['id']}) : {details}.")


def afficher_traces(
    traces: list[Trace],
    mode: str,
    noms_maladies: dict[str, str],
) -> None:
    if not traces:
        print("Aucune règle n'a produit de nouvelle conclusion.")
        return

    print("Explications :")
    for trace in traces:
        conclusion = _libelle_fait(trace["conclusion"], noms_maladies)
        if mode == "abrege":
            # Le mode abrégé garde la règle et sa raison, sans détailler chaque fait.
            print(
                f"- {trace['regle_id']} : {trace['explication']} "
                f"Conclusion : {conclusion}."
            )
            continue

        # Le mode détaillé expose le contexte complet de la déduction.
        print(f"\nRègle {trace['regle_id']} ({trace['strategie']})")
        if "paquet" in trace:
            print(f"Paquet : {trace['paquet']}.")
        print(trace["explication"])
        print("Prémisses utilisées :")
        for premisse in trace["premisses"]:
            print(f"- {_libelle_fait(premisse, noms_maladies)}")
        print(f"Conclusion : {conclusion}.")
        if "critere" in trace:
            libelle_critere = LIBELLES_CRITERES.get(
                trace["critere"],
                trace["critere"],
            )
            print(f"Critère de conflit : {libelle_critere}.")
        for candidat in trace.get("conflit", []):
            selection = " (sélectionnée)" if candidat["selectionnee"] else ""
            print(
                f"- règle candidate {candidat['regle_id']} : "
                f"score {candidat['score']}{selection}"
            )


def demander_explications(
    traces: list[Trace],
    regles: list[dict[str, Any]],
    faits: list[dict[str, Any]],
    resultats_maladies: set[str],
    noms_maladies: dict[str, str],
) -> None:
    # En l'absence de maladie, expliquer aussi les prémisses manquantes.
    if not resultats_maladies:
        afficher_premisses_manquantes(regles, faits, noms_maladies)

    if not traces:
        return

    # Ne poursuivre que sur une réponse reconnue afin d'éviter une sortie ambiguë.
    while True:
        choix = input(
            "Afficher les explications ? "
            "(n = non, a = abrégées, d = détaillées) : "
        ).strip().lower()
        if choix in {"n", "a", "d"}:
            break
        print("Choix invalide : entrez n, a ou d.")

    if choix == "a":
        afficher_traces(traces, "abrege", noms_maladies)
    elif choix == "d":
        afficher_traces(traces, "detaille", noms_maladies)
