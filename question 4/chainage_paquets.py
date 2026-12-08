"""Exploitation des règles par paquets ordonnés."""

from pathlib import Path

from coherence import BaseIncoherenteError, charger_base_coherente
from chainage_avant import chainage_avant
from explanations import ajouter_trace_urgence, demander_explications


FICHIER_JSON = Path(__file__).parent / "data" / "medical_knowledge.json"


def charger_base():
    return charger_base_coherente(FICHIER_JSON)


def chainage_par_paquets(
    faits,
    paquets,
    critere="plus_de_premisses",
    traces=None,
):
    """Exécute les paquets dans l'ordre, sans imposer d'ordre interne."""
    faits_courants = [dict(fait) for fait in faits]

    for paquet in paquets:
        if not paquet:
            continue
        # Chaque paquet forme son propre ensemble de règles en conflit.
        type_paquet = paquet[0]["alors"]["type"]
        faits_courants = chainage_avant(
            faits_courants,
            paquet,
            critere,
            traces,
            type_paquet,
        )

    return faits_courants


def construire_paquets(regles):
    """Regroupe les règles par type de conclusion."""
    paquets = {"maladie": [], "alerte": []}
    for regle in regles:
        type_conclusion = regle["alors"]["type"]
        if type_conclusion not in paquets:
            paquets[type_conclusion] = []
        paquets[type_conclusion].append(regle)
    return [paquet for paquet in paquets.values() if paquet]


def choisir_critere():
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
        print(erreur)
        raise SystemExit(1) from erreur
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
            {"patient": patient, "type": "temperature", "valeur": temperature},
            {"patient": patient, "type": "duree", "valeur": duree},
        ]
    )

    regles = base["regles"] + base.get("regles_profil", [])
    paquets = construire_paquets(regles)
    critere = choisir_critere()
    traces = []
    faits = chainage_par_paquets(faits_initiaux, paquets, critere, traces)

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
