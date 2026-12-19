"""Contrats d'intégration de l'arbitrage dans le candidat Gold S6."""
import sys
import unittest
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipelines"))
import s6_candidat as s6


class Candidat(unittest.TestCase):
    def test_perimetre_arbitre(self):
        plan = s6.lire_json("S4_RQ019_resolution.json")["plan"]
        dossiers = s6.arbitrage(plan)
        effectifs = Counter()
        for d in dossiers:
            effectifs[d["action"]] += len(d["cli"])
        self.assertEqual(effectifs, {"FUSION": 218, "SEPARATION": 40, "QUARANTAINE": 119})
        self.assertTrue(all(d["action"] == "QUARANTAINE" for d in dossiers if d["id"] in {"Q-012", "Q-033"}))
        with self.assertRaises(ValueError):
            s6.arbitrage({"excluded_cli": plan["excluded_cli"][:-1]})

    def test_exception_limitee_aux_cli_signature_et_population(self):
        cle = ("identites_PP", s6.s5.digest(("identité A",)), ("cli1", "cli2"))
        groupes = {("identité A",): {"cli1", "cli2"}, ("identité B",): {"cli1", "cli2"}}
        resultats, _ = s6.mesurer_collisions({"identites_PP": (groupes, 0), "autre": (groupes, 0)}, {cle: "Q"})
        self.assertEqual(resultats["identites_PP"]["nb_echecs"], 1)
        self.assertEqual(resultats["autre"]["nb_echecs"], 2)
        groupes[("identité A",)].add("cli3")
        resultats, _ = s6.mesurer_collisions({"identites_PP": (groupes, 0)}, {cle: "Q"})
        self.assertEqual(resultats["identites_PP"]["collisions_justifiees"], 0)

    def test_survie_bloc_postal_et_contacts_valides(self):
        a = dict(source_systeme="crm", identite_normalisee="DUPONT", prenom_normalise="LEA",
                 date_naissance=None, cp="01000", ville_normalisee="VILLE A", pays_iso="FR",
                 telephone_normalise="invalide", email_normalise=None)
        b = dict(a, source_systeme="cif", ville_normalisee="VILLE B", telephone_normalise="0612345678")
        self.assertEqual(s6.survie([a, b]), s6.survie([b, a]))
        self.assertEqual(s6.survie([a, b])["ville"], "VILLE A")
        self.assertEqual(s6.survie([a, b])["telephone"], "0612345678")


if __name__ == "__main__":
    unittest.main()
