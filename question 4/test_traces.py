"""Tests de traçage pour les trois stratégies d'inférence."""

import io
import unittest
from contextlib import redirect_stdout

from chainage_arriere import chainage_arriere
from chainage_avant import chainage_avant, charger_base
from chainage_paquets import chainage_par_paquets, construire_paquets
from explanations import afficher_premisses_manquantes, afficher_traces


class TestTraces(unittest.TestCase):
    def setUp(self):
        self.base = charger_base()
        self.regles = self.base["regles"] + self.base["regles_profil"]
        self.faits = [
            {"patient": "P1", "type": "symptome", "valeur": "fievre"},
            {"patient": "P1", "type": "symptome", "valeur": "toux"},
            {"patient": "P1", "type": "symptome", "valeur": "toux_seche"},
            {"patient": "P1", "type": "symptome", "valeur": "courbatures"},
            {"patient": "P1", "type": "age", "valeur": 30},
            {"patient": "P1", "type": "temperature", "valeur": 37.0},
            {"patient": "P1", "type": "duree", "valeur": 2},
        ]
        self.noms_maladies = {
            maladie["id"]: maladie["nom"]
            for maladie in self.base["maladies"]
        }

    def _verifier_grippe_et_bronchite(self, faits):
        maladies = {
            fait["valeur"]
            for fait in faits
            if fait.get("type") == "maladie"
        }
        self.assertIn("grippe", maladies)
        self.assertIn("bronchite", maladies)

    def test_chainage_avant_trace_regles_et_choix_de_conflit(self):
        traces = []
        faits = chainage_avant(
            self.faits,
            self.regles,
            "plus_de_premisses",
            traces,
        )

        self._verifier_grippe_et_bronchite(faits)
        trace_grippe = next(
            trace for trace in traces if trace["regle_id"] == "maladie_grippe_1"
        )
        self.assertEqual("plus_de_premisses", trace_grippe["critere"])
        self.assertTrue(
            any(
                candidat["regle_id"] == "maladie_bronchite_1"
                for candidat in trace_grippe["conflit"]
            )
        )
        self.assertTrue(
            any(candidat["selectionnee"] for candidat in trace_grippe["conflit"])
        )

    def test_chainage_arriere_trace_la_preuve_de_l_objectif(self):
        traces = []
        faits = chainage_arriere(
            self.faits,
            self.regles,
            [{"patient": "P1", "type": "maladie", "valeur": "grippe"}],
            "plus_de_premisses",
            traces,
        )

        maladies = {
            fait["valeur"]
            for fait in faits
            if fait.get("type") == "maladie"
        }
        self.assertIn("grippe", maladies)
        self.assertNotIn("bronchite", maladies)
        self.assertTrue(
            any(trace["regle_id"] == "maladie_grippe_1" for trace in traces)
        )

    def test_chainage_par_paquets_identifie_le_paquet_dans_la_trace(self):
        traces = []
        faits = chainage_par_paquets(
            self.faits,
            construire_paquets(self.regles),
            "plus_de_premisses",
            traces,
        )

        self._verifier_grippe_et_bronchite(faits)
        self.assertTrue(
            any(
                trace.get("paquet") == "maladie"
                and trace["regle_id"] == "maladie_grippe_1"
                for trace in traces
            )
        )

    def test_mode_detaille_affiche_premisses_et_conclusion(self):
        traces = []
        chainage_avant(self.faits, self.regles, traces=traces)
        sortie = io.StringIO()

        with redirect_stdout(sortie):
            afficher_traces(traces, "detaille", self.noms_maladies)

        self.assertIn("maladie_grippe_1", sortie.getvalue())
        self.assertIn("symptôme : fievre", sortie.getvalue())
        self.assertIn("Grippe", sortie.getvalue())

    def test_mode_abrege_affiche_la_regle_et_sa_raison(self):
        traces = []
        chainage_avant(self.faits, self.regles, traces=traces)
        sortie = io.StringIO()

        with redirect_stdout(sortie):
            afficher_traces(traces, "abrege", self.noms_maladies)

        self.assertIn("maladie_grippe_1", sortie.getvalue())
        self.assertIn("cette combinaison est associée", sortie.getvalue())

    def test_absence_de_diagnostic_affiche_les_premisses_manquantes(self):
        sortie = io.StringIO()
        faits = [self.faits[0]]

        with redirect_stdout(sortie):
            afficher_premisses_manquantes(
                self.regles,
                faits,
                self.noms_maladies,
            )

        self.assertIn("Aucune maladie n'a été déduite", sortie.getvalue())
        self.assertIn("maladie_rhume_1", sortie.getvalue())
        self.assertIn("nez qui coule", sortie.getvalue())


if __name__ == "__main__":
    unittest.main()
