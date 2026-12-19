"""Refus d'une preuve S6 incomplète ou d'une quarantaine modifiée."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipelines"))
import s6_publication as publication


class PreuvesPublication(unittest.TestCase):
    def setUp(self):
        _, self.rapport, _ = publication.lire_approbation()
        self.mesures = [{k: v for k, v in m.items() if k != "mesure_id"} for m in self.rapport["mesures"]]
        self.quarantaine = deepcopy(self.rapport["controle_quarantaine"])

    def verifier(self):
        publication.verifier_resultats(
            self.mesures, self.rapport["conservation"], self.rapport["collisions_RQ019"],
            self.quarantaine, {k: v["maintenus"] for k, v in self.rapport["dependances_RQ019"].items()},
            self.rapport,
        )

    def test_preuve_liee_a_d32(self):
        self.verifier()

    def test_mesure_absente_bloque(self):
        self.mesures.pop()
        with self.assertRaisesRegex(ValueError, "Mesures opérationnelles"):
            self.verifier()

    def test_source_refusee_bloque(self):
        self.quarantaine["sources_refusees_presentes"] += 1
        with self.assertRaisesRegex(ValueError, "quarantaine"):
            self.verifier()
