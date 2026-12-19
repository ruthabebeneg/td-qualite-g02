"""Instruction Steward S6 : complétude et règles de recommandation, sans base."""
import json
import subprocess
import sys
import tempfile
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
        # Sortie dans un dossier temporaire : le test ne modifie aucun fichier versionné.
        with tempfile.TemporaryDirectory() as sortie:
            subprocess.run([sys.executable, '-I', str(ROOT / 'pipelines' / 's6_steward_instruction.py'),
                            str(ROOT), sortie], check=True, capture_output=True)
            cls.d = json.loads((Path(sortie) / 'reports' / 'S6_steward_instruction.json').read_text(encoding='utf-8'))
        cls.versionne = json.loads((ROOT / 'reports' / 'S6_steward_instruction.json').read_text(encoding='utf-8'))

    def test_complet_377_et_23(self):
        c = self.d['controles']
        self.assertTrue(c['complet'])
        self.assertEqual(c['cli_exclus_instruits'], 377)
        self.assertEqual(c['consolidations_instruites'], 23)
        self.assertEqual(self.d['bilan']['exclus_377']['cli'], 377)

    def test_rapport_versionne_a_jour(self):
        for cle in ('entrees_sha256', 'bilan', 'controles', 'dossiers'):
            self.assertEqual(self.d[cle], self.versionne[cle], cle)

    def test_empreintes_entrees_versionnees(self):
        nom = next(k for k in self.d['entrees_sha256'] if 'signatures_' in k)
        self.assertIn(self.d['entrees_sha256'][nom], nom)

    def test_aucune_decision_ni_publication(self):
        self.assertFalse(self.d['publication_modifiee'])
        self.assertTrue(all(x['decision_owner'] == 'EN_ATTENTE' for x in self.d['dossiers']))

    def test_rejeu_preserve_arbitrage_owner(self):
        with tempfile.TemporaryDirectory() as sortie:
            registre = Path(sortie) / 'livrables/preuves/S6_dossier_identites_Ruth.csv'
            registre.parent.mkdir(parents=True)
            contenu = 'decision_owner;date_decision;commentaire_owner\nREFUSE;2026-12-19;À vérifier\n'
            registre.write_text(contenu, encoding='utf-8-sig')
            resultat = subprocess.run(
                [sys.executable, '-I', str(ROOT / 'pipelines/s6_steward_instruction.py'), str(ROOT), sortie],
                capture_output=True, text=True,
            )
            self.assertNotEqual(resultat.returncode, 0)
            self.assertIn('Registre Owner renseigné', resultat.stderr)
            self.assertEqual(registre.read_text(encoding='utf-8-sig'), contenu)


if __name__ == '__main__':
    unittest.main()
