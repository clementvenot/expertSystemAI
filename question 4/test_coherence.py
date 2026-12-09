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
        # Chaque test travaille sur une nouvelle lecture de la base Q4.
        with CHEMIN_BASE.open(encoding="utf-8") as fichier:
            self.base = json.load(fichier)

    def test_base_du_projet_est_coherente(self):
        # La base livrée doit satisfaire tous les contrôles sans erreur.
        self.assertEqual([], verifier_coherence(self.base))

    def test_symptome_inconnu_dans_une_regle_est_signale(self):
        # Vérifier la détection d'une référence de prémisse absente du vocabulaire.
        base = copy.deepcopy(self.base)
        base["regles"][0]["si"][0]["valeur"] = "symptome_inconnu"

        erreurs = verifier_coherence(base)

        self.assertTrue(any("symptôme inconnu" in erreur for erreur in erreurs))

    def test_intervalle_numerique_invalide_est_signale(self):
        # Les bornes d'une condition numérique doivent être ordonnées.
        base = copy.deepcopy(self.base)
        base["regles_profil"][0]["si"][1]["valeur"] = {
            "minimum": 40,
            "maximum": 37,
        }

        erreurs = verifier_coherence(base)

        self.assertTrue(any("minimum supérieure au maximum" in erreur for erreur in erreurs))

    def test_regle_dupliquee_est_signalee(self):
        # Une copie exacte d'une règle ne doit pas passer inaperçue.
        base = copy.deepcopy(self.base)
        base["regles"].append(copy.deepcopy(base["regles"][0]))

        erreurs = verifier_coherence(base)

        self.assertTrue(any("duplique une règle" in erreur for erreur in erreurs))

    def test_identifiant_et_explication_sont_obligatoires(self):
        # Q4 exige les métadonnées nécessaires pour retrouver et expliquer chaque règle.
        base = copy.deepcopy(self.base)
        del base["regles"][0]["id"]
        del base["regles"][1]["explication"]

        erreurs = verifier_coherence(base)

        self.assertTrue(any("regles[0].id" in erreur for erreur in erreurs))
        self.assertTrue(any("regles[1].explication" in erreur for erreur in erreurs))

    def test_base_incoherente_est_refusee_au_chargement(self):
        # Vérifier le point d'entrée de chargement, pas seulement le validateur isolé.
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
