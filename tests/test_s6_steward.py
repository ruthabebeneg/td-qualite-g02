"""Instruction Steward S6 : complétude et règles de recommandation, sans base."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pipelines'))
import s6_steward_instruction as s6


def preuve(conflits=(), partages=(), labels=()):
    return {'conflits': list(conflits), 'contacts_valides_partages': list(partages),
            'labels_enseignant': list(labels)}


class RecommandationExclus(unittest.TestCase):
    def test_identite_adresse_contact_partage_fusion(self):
        self.assertEqual(s6.recommander_exclu(preuve(['ville_normalisee'], ['telephone_normalise']))[0],
                         'FUSION_PROPOSEE')

    def test_naissance_differente_contact_partage_arbitrage(self):
        self.assertEqual(s6.recommander_exclu(preuve(['date_naissance'], ['email_normalise']))[0], 'A_ARBITRER')

    def test_naissance_differente_sans_contact_separation(self):
        self.assertEqual(s6.recommander_exclu(preuve(['date_naissance']))[0], 'SEPARATION_PROPOSEE')

    def test_adresse_et_contacts_differents_separation(self):
        p = preuve(['adresse_normalisee', 'cp', 'telephone_normalise'])
        self.assertEqual(s6.recommander_exclu(p)[0], 'SEPARATION_PROPOSEE')

    def test_aucun_contact_partage_arbitrage(self):
        self.assertEqual(s6.recommander_exclu(preuve(['ville_normalisee']))[0], 'A_ARBITRER')

    def test_contact_divergent_arbitrage(self):
        p = preuve(['email_normalise'], ['telephone_normalise'])
        self.assertEqual(s6.recommander_exclu(p)[0], 'A_ARBITRER')

    def test_label_negatif_prime(self):
        p = preuve([], ['telephone_normalise'], [{'meme_personne': 0}])
        self.assertEqual(s6.recommander_exclu(p)[0], 'SEPARATION_PROPOSEE')


class Livrable(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        subprocess.run([sys.executable, '-I', str(ROOT / 'pipelines' / 's6_steward_instruction.py'), str(ROOT)],
                       check=True, capture_output=True)
        cls.d = json.loads((ROOT / 'reports' / 'S6_steward_instruction.json').read_text(encoding='utf-8'))

    def test_complet_377_et_23(self):
        c = self.d['controles']
        self.assertTrue(c['complet'])
        self.assertEqual(c['cli_exclus_instruits'], 377)
        self.assertEqual(c['consolidations_instruites'], 23)
        self.assertEqual(self.d['bilan']['exclus_377']['cli'], 377)

    def test_aucune_decision_ni_publication(self):
        self.assertFalse(self.d['publication_modifiee'])
        self.assertTrue(all(x['decision_owner'] == 'EN_ATTENTE' for x in self.d['dossiers']))


if __name__ == '__main__':
    unittest.main()
