"""Tests des critères de cohérence de la base médicale."""

import copy
import json
import tempfile
import unittest
from pathlib import Path

from coherence import (
    BaseIncoherenteError,
    charger_base_coherente,
    verifier_coherence,
)


CHEMIN_BASE = Path(__file__).parent / "data" / "medical_knowledge.json"


class TestCoherence(unittest.TestCase):
    def setUp(self):
        # Recharger une copie de la base réelle pour que chaque test parte du
        # même état non modifié.
        with CHEMIN_BASE.open(encoding="utf-8") as fichier:
            self.base = json.load(fichier)

    def test_base_du_projet_est_coherente(self):
        # La base livrée doit passer sans produire de messages d'erreur.
        self.assertEqual([], verifier_coherence(self.base))

    def test_symptome_inconnu_dans_une_regle_est_signale(self):
        # Modifier une seule référence vérifie le lien entre règles et vocabulaire.
        base = copy.deepcopy(self.base)
        base["regles"][0]["si"][0]["valeur"] = "symptome_inconnu"

        erreurs = verifier_coherence(base)

        self.assertTrue(any("symptôme inconnu" in erreur for erreur in erreurs))

    def test_intervalle_numerique_invalide_est_signale(self):
        # Un seuil minimal supérieur au maximal est impossible à satisfaire.
        base = copy.deepcopy(self.base)
        base["regles_profil"][0]["si"][1]["valeur"] = {
            "minimum": 40,
            "maximum": 37,
        }

        erreurs = verifier_coherence(base)

        self.assertTrue(any("minimum supérieure au maximum" in erreur for erreur in erreurs))

    def test_regle_dupliquee_est_signalee(self):
        # Copier une règle complète doit être détecté comme une redondance.
        base = copy.deepcopy(self.base)
        base["regles"].append(copy.deepcopy(base["regles"][0]))

        erreurs = verifier_coherence(base)

        self.assertTrue(any("duplique une règle" in erreur for erreur in erreurs))

    def test_base_incoherente_est_refusee_au_chargement(self):
        # Le validateur doit bloquer le chargement, pas seulement retourner un avertissement.
        base = copy.deepcopy(self.base)
        base["symptomes"].append("fievre")

        with tempfile.TemporaryDirectory() as dossier:
            chemin = Path(dossier) / "base.json"
            with chemin.open("w", encoding="utf-8") as fichier:
                json.dump(base, fichier)

            with self.assertRaises(BaseIncoherenteError):
                charger_base_coherente(chemin)


if __name__ == "__main__":
    unittest.main()
