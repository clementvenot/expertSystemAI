"""Exploitation des règles par paquets ordonnés."""

import json
from pathlib import Path

from chainage_avant import chainage_avant


FICHIER_JSON = Path(__file__).parent / "data" / "medical_knowledge.json"


def charger_base():
    # Le fichier de connaissances est local au dossier de cette version.
    with FICHIER_JSON.open(encoding="utf-8") as fichier:
        return json.load(fichier)


def chainage_par_paquets(faits, paquets):
    """Exécute les paquets dans l'ordre, sans imposer d'ordre interne."""
    faits_courants = [dict(fait) for fait in faits]

    for paquet in paquets:
        # Les conclusions d'un paquet deviennent des faits disponibles pour
        # tous les paquets exécutés ensuite.
        faits_courants = chainage_avant(faits_courants, paquet)

    return faits_courants


def construire_paquets(regles):
    """Regroupe les règles par type de conclusion."""
    # L'ordre de création du dictionnaire fixe l'ordre maladie puis alerte.
    paquets = {"maladie": [], "alerte": []}
    for regle in regles:
        type_conclusion = regle["alors"]["type"]
        if type_conclusion not in paquets:
            paquets[type_conclusion] = []
        paquets[type_conclusion].append(regle)
    # Ignorer les catégories sans règle évite une exécution inutile.
    return [paquet for paquet in paquets.values() if paquet]


def main():
    base = charger_base()
    # Construire les faits patient une seule fois; chaque paquet les enrichira.
    patient = input("Identifiant du patient : ")
    age = int(input("Âge : "))
    temperature = float(input("Température : "))
    duree = int(input("Durée des symptômes (en jours) : "))

    print("Symptômes possibles :")
    for symptome in base["symptomes"]:
        print(f"- {symptome}")

    symptomes = set(input("Symptômes : ").lower().split())
    symptomes_valides = set(base["symptomes"])
    faits_initiaux = [
        {"patient": patient, "type": "symptome", "valeur": symptome}
        for symptome in symptomes & symptomes_valides
    ]
    faits_initiaux.extend(
        [
            {"patient": patient, "type": "age", "valeur": age},
            {"patient": patient, "type": "temperature", "valeur": temperature},
            {"patient": patient, "type": "duree", "valeur": duree},
        ]
    )

    # Séparer les règles par leur type de conclusion avant l'inférence.
    regles = base["regles"] + base.get("regles_profil", [])
    paquets = construire_paquets(regles)
    faits = chainage_par_paquets(faits_initiaux, paquets)

    maladies = {
        maladie["id"]: maladie["nom"]
        for maladie in base["maladies"]
    }
    # Les identifiants internes sont traduits en noms lisibles pour l'utilisateur.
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

    # Cette vérification directe ne dépend pas de l'ordre des paquets.
    if symptomes & set(base["urgence"]):
        print("Consultez rapidement un médecin.")


if __name__ == "__main__":
    main()
