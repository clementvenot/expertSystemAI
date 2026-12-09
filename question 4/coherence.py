"""Vérification de cohérence de la base de connaissances médicale."""

import json
import math
from pathlib import Path
from typing import Any


TYPES_FAIT = {
    "symptome",
    "maladie",
    "alerte",
    "age",
    "temperature",
    "duree",
}
TYPES_NUMERIQUES = {"age", "temperature", "duree"}


class BaseIncoherenteError(ValueError):
    """Erreur levée lorsque la base ne respecte pas les critères définis."""


def _texte_non_vide(valeur: Any) -> bool:
    return isinstance(valeur, str) and bool(valeur.strip())


def _nombre_fini(valeur: Any) -> bool:
    # Le type exact écarte les booléens (sous-classes de int); les nombres
    # infinis et NaN ne sont pas des seuils utilisables.
    if type(valeur) not in (int, float):
        return False
    try:
        return math.isfinite(valeur)
    except OverflowError:
        return False


def _signature(valeur: Any) -> str:
    # Trier les clés rend la signature indépendante de leur ordre dans le JSON.
    return json.dumps(valeur, sort_keys=True, ensure_ascii=False)


def verifier_coherence(base: Any) -> list[str]:
    """Retourne les incohérences structurelles et référentielles détectées."""
    erreurs = []
    # Construire les vocabulaires de référence avant de contrôler leurs usages.
    if not isinstance(base, dict):
        return ["La racine de la base doit être un objet JSON."]

    symptomes_source = base.get("symptomes")
    symptomes = set()
    if not isinstance(symptomes_source, list):
        erreurs.append("'symptomes' doit être une liste.")
    else:
        for index, symptome in enumerate(symptomes_source):
            if not _texte_non_vide(symptome):
                erreurs.append(f"symptomes[{index}] doit être un texte non vide.")
            elif symptome in symptomes:
                erreurs.append(f"Symptôme déclaré plusieurs fois : {symptome}.")
            else:
                symptomes.add(symptome)

    # Vérifier l'unicité des identifiants maladie et les symptômes associés.
    maladies_source = base.get("maladies")
    maladies = set()
    if not isinstance(maladies_source, list):
        erreurs.append("'maladies' doit être une liste.")
    else:
        for index, maladie in enumerate(maladies_source):
            chemin = f"maladies[{index}]"
            if not isinstance(maladie, dict):
                erreurs.append(f"{chemin} doit être un objet.")
                continue

            identifiant = maladie.get("id")
            if not _texte_non_vide(identifiant):
                erreurs.append(f"{chemin}.id doit être un texte non vide.")
            elif identifiant in maladies:
                erreurs.append(f"Identifiant de maladie déclaré plusieurs fois : {identifiant}.")
            else:
                maladies.add(identifiant)

            if not _texte_non_vide(maladie.get("nom")):
                erreurs.append(f"{chemin}.nom doit être un texte non vide.")

            symptomes_maladie = maladie.get("symptomes")
            if not isinstance(symptomes_maladie, list) or not symptomes_maladie:
                erreurs.append(f"{chemin}.symptomes doit être une liste non vide.")
                continue
            symptomes_maladie_vus = set()
            for symptome in symptomes_maladie:
                if not _texte_non_vide(symptome) or symptome not in symptomes:
                    erreurs.append(
                        f"{chemin} référence un symptôme inconnu : {symptome!r}."
                    )
                elif symptome in symptomes_maladie_vus:
                    erreurs.append(
                        f"{chemin} déclare plusieurs fois le symptôme {symptome}."
                    )
                else:
                    symptomes_maladie_vus.add(symptome)

    # Regrouper les règles maladie et profil pour leur appliquer les mêmes
    # validations de prémisses et de conclusions.
    regles = []
    for section in ("regles", "regles_profil"):
        if section not in base and section == "regles_profil":
            continue
        regles_source = base.get(section)
        if not isinstance(regles_source, list) or (
            section == "regles" and not regles_source
        ):
            erreurs.append(f"'{section}' doit être une liste non vide.")
            continue
        regles.extend((section, index, regle) for index, regle in enumerate(regles_source))

    # Cette liste permet de repérer les prémisses qui pointent vers une alerte
    # qu'aucune règle ne produit.
    alertes = {
        regle.get("alors", {}).get("valeur")
        for _, _, regle in regles
        if isinstance(regle, dict)
        and isinstance(regle.get("alors"), dict)
        and regle["alors"].get("type") == "alerte"
        and _texte_non_vide(regle["alors"].get("valeur"))
    }

    # Q4 ajoute aussi l'unicité des identifiants et la présence d'une explication.
    regles_vues = set()
    identifiants_regles = set()
    for section, index, regle in regles:
        chemin = f"{section}[{index}]"
        if not isinstance(regle, dict):
            erreurs.append(f"{chemin} doit être un objet.")
            continue

        identifiant_regle = regle.get("id")
        if not _texte_non_vide(identifiant_regle):
            erreurs.append(f"{chemin}.id doit être un texte non vide.")
        elif identifiant_regle in identifiants_regles:
            erreurs.append(
                f"Identifiant de règle déclaré plusieurs fois : {identifiant_regle}."
            )
        else:
            identifiants_regles.add(identifiant_regle)
        if not _texte_non_vide(regle.get("explication")):
            erreurs.append(f"{chemin}.explication doit être un texte non vide.")

        # Après les métadonnées Q4, vérifier chaque prémisse et sa valeur selon
        # le type de fait déclaré.
        conditions = regle.get("si")
        if not isinstance(conditions, list) or not conditions:
            erreurs.append(f"{chemin}.si doit être une liste non vide.")
            conditions = []

        signatures_conditions = []
        conditions_vues = set()
        for index_condition, condition in enumerate(conditions):
            chemin_condition = f"{chemin}.si[{index_condition}]"
            if not isinstance(condition, dict):
                erreurs.append(f"{chemin_condition} doit être un objet.")
                continue
            if not _texte_non_vide(condition.get("patient")):
                erreurs.append(f"{chemin_condition}.patient doit être un texte non vide.")

            type_fait = condition.get("type")
            valeur = condition.get("valeur")
            if not isinstance(type_fait, str) or type_fait not in TYPES_FAIT:
                erreurs.append(f"{chemin_condition} utilise un type de fait inconnu.")
            elif "valeur" not in condition:
                erreurs.append(f"{chemin_condition}.valeur est obligatoire.")
            elif type_fait == "symptome":
                if not _texte_non_vide(valeur) or valeur not in symptomes:
                    erreurs.append(
                        f"{chemin_condition} référence un symptôme inconnu : {valeur!r}."
                    )
            elif type_fait == "maladie":
                if not _texte_non_vide(valeur) or valeur not in maladies:
                    erreurs.append(
                        f"{chemin_condition} référence une maladie inconnue : {valeur!r}."
                    )
            elif type_fait == "alerte":
                if not _texte_non_vide(valeur) or valeur not in alertes:
                    erreurs.append(
                        f"{chemin_condition} référence une alerte non produite : {valeur!r}."
                    )
            elif type_fait in TYPES_NUMERIQUES:
                if isinstance(valeur, dict):
                    bornes_valides = (
                        bool(valeur)
                        and set(valeur).issubset({"minimum", "maximum"})
                        and all(_nombre_fini(borne) for borne in valeur.values())
                    )
                    if not bornes_valides:
                        erreurs.append(
                            f"{chemin_condition}.valeur doit contenir des bornes numériques valides."
                        )
                    elif (
                        "minimum" in valeur
                        and "maximum" in valeur
                        and valeur["minimum"] > valeur["maximum"]
                    ):
                        erreurs.append(
                            f"{chemin_condition} a une borne minimum supérieure au maximum."
                        )
                elif not _nombre_fini(valeur):
                    erreurs.append(
                        f"{chemin_condition}.valeur doit être numérique."
                    )
            signature = _signature(condition)
            if signature in conditions_vues:
                erreurs.append(f"{chemin} répète une même prémisse.")
            conditions_vues.add(signature)
            signatures_conditions.append(signature)

        # Contrôler que la conclusion est complète et référencée dans la base.
        conclusion = regle.get("alors")
        if not isinstance(conclusion, dict):
            erreurs.append(f"{chemin}.alors doit être un objet.")
            continue
        if not _texte_non_vide(conclusion.get("patient")):
            erreurs.append(f"{chemin}.alors.patient doit être un texte non vide.")

        type_conclusion = conclusion.get("type")
        valeur_conclusion = conclusion.get("valeur")
        if type_conclusion == "maladie":
            if not _texte_non_vide(valeur_conclusion) or valeur_conclusion not in maladies:
                erreurs.append(
                    f"{chemin}.alors référence une maladie inconnue : {valeur_conclusion!r}."
                )
        elif type_conclusion == "alerte":
            if not _texte_non_vide(valeur_conclusion):
                erreurs.append(f"{chemin}.alors.valeur doit être une alerte non vide.")
        else:
            erreurs.append(
                f"{chemin}.alors.type doit être 'maladie' ou 'alerte'."
            )

        # Une règle est identifiée par ses prémisses et sa conclusion, sans
        # dépendre de l'ordre dans lequel les prémisses sont déclarées.
        signature_regle = (
            tuple(sorted(signatures_conditions)),
            _signature(conclusion),
        )
        if signature_regle in regles_vues:
            erreurs.append(f"{chemin} duplique une règle déjà déclarée.")
        regles_vues.add(signature_regle)

    # Les symptômes d'urgence sont validés séparément des règles de production.
    urgences = base.get("urgence")
    if not isinstance(urgences, list):
        erreurs.append("'urgence' doit être une liste.")
    else:
        urgences_vues = set()
        for symptome in urgences:
            if not _texte_non_vide(symptome) or symptome not in symptomes:
                erreurs.append(f"Symptôme d'urgence inconnu : {symptome!r}.")
            elif symptome in urgences_vues:
                erreurs.append(f"Symptôme d'urgence déclaré plusieurs fois : {symptome}.")
            else:
                urgences_vues.add(symptome)

    return erreurs


def charger_base_coherente(chemin: Path) -> dict[str, Any]:
    with chemin.open(encoding="utf-8") as fichier:
        base = json.load(fichier)

    # Rassembler tous les problèmes avant de lever une seule erreur lisible.
    erreurs = verifier_coherence(base)
    if erreurs:
        details = "\n".join(f"- {erreur}" for erreur in erreurs)
        raise BaseIncoherenteError(
            f"Base de connaissances incohérente :\n{details}"
        )
    return base


def main() -> None:
    # Mode autonome utile pour contrôler le JSON sans lancer d'inférence.
    chemin = Path(__file__).parent / "data" / "medical_knowledge.json"
    try:
        charger_base_coherente(chemin)
    except BaseIncoherenteError as erreur:
        print(erreur)
        raise SystemExit(1) from erreur
    print("La base de connaissances est cohérente.")


if __name__ == "__main__":
    main()
