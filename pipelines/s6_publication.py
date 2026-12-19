"""Certification et publication opérationnelles du périmètre approuvé par D-32.

La connexion principale utilise runtime_config. La copie approuvée est lue via
S6_CANDIDAT_HOST et S6_CANDIDAT_PASSWORD (compte défini par S6_CANDIDAT_USER).
Les données sources restent sur leurs instances.
"""
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

import s4_rq019 as rq
import s5_controles as qc
import s5_engineering as s5
import s6_candidat as candidat
from runtime_config import database_url
from s5_preuves import write_report

ROOT = Path(__file__).resolve().parents[1]
LAYOUT = s5.Layout()
BATCH = rq.BATCH


def verifier(condition, message):
    if not condition:
        raise ValueError(message)


def cle(m):
    return m["couche"], m["rule_id"], m["table_logique"]


def lire_approbation():
    owner = candidat.lire_json("S6_VALIDATION_DATA_OWNER.json")
    path = ROOT / "reports/S6_controle_candidat.json"
    verifier(hashlib.sha256(path.read_bytes()).hexdigest() == owner["rapport_controle_sha256"],
             "Rapport différent de D-32")
    rapport = json.loads(path.read_bytes())
    plan_sha = candidat.lire_json("S4_RQ019_resolution.json")["plan"]["sha256"]
    config = s5.digest({"version": hashlib.sha256(Path(candidat.__file__).read_bytes()).hexdigest(),
                        "arbitrage": candidat.REGISTRE_SHA, "reference": plan_sha})
    verifier(config == owner["configuration_sha256"] == rapport["configuration_sha256"]
             and owner["registre_sha256"] == rapport["registre_sha256"] == candidat.REGISTRE_SHA
             and owner["batch_id"] == BATCH and "D-32" in owner["decisions_journal"],
             "Configuration ou lot différent de D-32")
    return owner, rapport, plan_sha


def verifier_contenu(cx, owner):
    gold = s5.fingerprint_gold(cx, BATCH)
    historique = s5._history(cx, BATCH, LAYOUT)
    manifeste = s5._manifest(cx, BATCH, LAYOUT)
    verifier(manifeste and manifeste["etat"] == "ACCEPTE_OWNER_S6"
             and s5.owner_valid(owner, BATCH, manifeste, gold["sha256"], historique["sha256"]),
             "L'approbation ne couvre pas ce contenu")
    verifier(s5.fingerprint_table(cx, "gold", "xref_identifiants")["sha256"] == owner["xref_sha256"],
             "Rattachements différents de D-32")
    return gold, historique, manifeste


def lire_mesures_source(engine, owner, rapport):
    with s5.coherent_connection(engine) as cx:
        verifier(cx.execute(text("SELECT @@hostname")).scalar_one() == "dq-s6-candidat", "Copie S6 attendue")
        verifier_contenu(cx, owner)
        ids = {m["mesure_id"] for m in rapport["mesures"]}
        mesures = s5.rows(cx, """SELECT id,batch_id,couche,rule_id,table_cible,nb_testees,nb_echecs,mesure_le
                                 FROM dq.dq_history WHERE batch_id=:b ORDER BY id""", {"b": BATCH})
        selection = [m for m in mesures if m["id"] in ids]
        verifier(len(selection) == len(ids) == len(rapport["mesures"]), "Historique S6 incomplet")
        return selection


def verifier_resultats(mesures, conservation, collisions, quarantaine, restants, rapport):
    attendues = {cle(m): {k: v for k, v in m.items() if k != "mesure_id"} for m in rapport["mesures"]}
    verifier(len(mesures) == len(attendues) and {cle(m): m for m in mesures} == attendues,
             "Mesures opérationnelles différentes du rapport approuvé")
    qc._validate_conservation(mesures, conservation)
    verifier(conservation == rapport["conservation"] and quarantaine == rapport["controle_quarantaine"]
             and restants == {k: v["maintenus"] for k, v in rapport["dependances_RQ019"].items()}
             and sorted(collisions, key=s5.digest) == sorted(rapport["collisions_RQ019"], key=s5.digest),
             "Écart de conservation, de quarantaine ou de séparation")


def preparer(engine, owner, rapport, plan_sha, historique_source, precedent):
    with s5.coherent_connection(engine) as cx:
        s5.assert_transactional(cx, LAYOUT)
        qc._assert_single_batch(cx, BATCH)
        manifeste = s5._manifest(cx, BATCH, LAYOUT)
        etat = rq._read(cx, "dq", "rq019_etat")
        verifier(len(etat) == 1 and etat[0]["batch_id"] == BATCH and etat[0]["etat"] == "APPLIQUE",
                 "État de référence S4 inconnu")
        plan = json.loads(etat[0]["plan_json"])
        verifier(s5.digest({k: v for k, v in plan.items() if k != "sha256"}) == plan_sha, "Plan S4 altéré")
        rq._verify_reference(cx, json.loads(etat[0]["reference_json"]), "dq")
        dossiers = candidat.arbitrage(plan)
        if manifeste["configuration_sha256"] == precedent["manifeste"]["configuration_sha256"]:
            verifier(s5.fingerprint_gold(cx, BATCH) == precedent["gold"]
                     and s5._history(cx, BATCH, LAYOUT)["sha256"] == precedent["history_sha256"],
                     "État opérationnel différent du point de départ certifié S5")
            exceptions = candidat.construire(cx, plan, dossiers)
            # Conserver les ID et dates des 74 mesures inclus dans l'empreinte approuvée.
            rq._insert(cx, "dq", "dq_history", historique_source)
            cx.execute(text("""UPDATE dq.s4_manifeste SET configuration_sha256=:cfg,
                               etat='ACCEPTE_OWNER_S6',accepte=1 WHERE batch_id=:b"""),
                       {"cfg": owner["configuration_sha256"], "b": BATCH})
        else:
            verifier(manifeste["configuration_sha256"] == owner["configuration_sha256"], "Configuration inconnue")
            separes = {d["cli"]: d["id"] for d in dossiers if d["action"] == "SEPARATION"}
            exceptions = {(g["scope"], g["signature_sha256"], tuple(sorted(g["cli"]))): separes[tuple(sorted(g["cli"]))]
                          for g in plan["classifications"] if tuple(sorted(g["cli"])) in separes}
        gold, historique, manifeste = verifier_contenu(cx, owner)
        mesures, conservation, collisions, quarantaine, restants = candidat.mesurer(cx, dossiers, exceptions)
        verifier_resultats(mesures, conservation, collisions, quarantaine, restants, rapport)
        catalogue = s5._catalogue(cx, LAYOUT)
        scopes = qc.expected_scopes(cx, BATCH, LAYOUT, catalogue)
        valeurs = {cle(m): m for m in mesures}
        controles = [{"scope": sc, "nb_testees": valeurs[cle(sc)]["nb_testees"],
                      "nb_echecs": valeurs[cle(sc)]["nb_echecs"]} for sc in scopes]
        verifier(len(scopes) == rapport["controles_bloquants_attendus"]
                 and all(m["nb_testees"] > 0 and not m["nb_echecs"] for m in controles),
                 "Contrôle bloquant absent ou en échec")
        return {"synthetique": False, "batch_id": BATCH, "schema_gold": LAYOUT.gold, "schema_dq": LAYOUT.dq,
                "gold_sha256": gold["sha256"], "history_sha256": historique["sha256"], "configuration": manifeste,
                "catalogue_sha256": s5.digest(catalogue), "politique_sha256": s5.policy_fingerprint(catalogue, LAYOUT),
                "contenu_controles_sha256": s5.control_content(cx, LAYOUT), "scopes_sha256": s5.digest(scopes),
                "mesures_executees": controles, "rapport_S6_sha256": owner["rapport_controle_sha256"]}


def etat_crm(cx):
    sortie = {}
    for _, dst in s5.MAPPING:
        autre = cx.execute(text(f"SELECT 1 FROM {s5.table(LAYOUT.target, dst)} "
                                "WHERE _batch_id IS NULL OR _batch_id<>:b LIMIT 1"), {"b": BATCH}).first()
        verifier(autre is None, "Lot étranger dans le CRM")
        sortie[dst] = s5.fingerprint_table(cx, LAYOUT.target, dst, BATCH)
    return sortie


def publier(engine, copie):
    owner, rapport, plan_sha = lire_approbation()
    precedent = candidat.lire_json("S5_certificat_final.json")
    entrees = lire_mesures_source(copie, owner, rapport)
    # Sérialise le rejeu complet. Chaque étape conserve le verrou partagé du projet.
    with engine.connect() as verrou:
        verifier(verrou.execute(text("SELECT GET_LOCK('s6_publication',0)")).scalar_one() == 1,
                 "Publication S6 concurrente")
        try:
            print("Vérification du lot opérationnel et recalcul des mesures", flush=True)
            att = preparer(engine, owner, rapport, plan_sha, entrees, precedent)
            print("Émission du certificat", flush=True)
            certificat = s5.certify(engine, BATCH, owner, certificat_id="S6-" + s5.digest(att)[:27],
                                    measurement_attestation=att)
            write_report(ROOT / "reports/S6_certificat_final.json", certificat)
            verifier(certificat["decision"] == "GO", "Certificat NO_GO")
            cid = certificat["certificat_id"]
            with s5.coherent_connection(engine) as cx:
                pubs = s5.rows(cx, "SELECT preuve FROM dq.s5_publication WHERE certificat_id=:cid "
                                   "AND batch_id=:b ORDER BY publie_le DESC", {"cid": cid, "b": BATCH})
                verifier(len(pubs) <= 1, "Plusieurs publications pour ce certificat")
                attendu = certificat if pubs else precedent
                verifier(etat_crm(cx) == {dst: attendu["gold"]["tables"][src] for src, dst in s5.MAPPING},
                         "État de la cible différent de la dernière publication attendue")
            print("Publication transactionnelle et rapprochement CRM", flush=True)
            journal = json.loads(pubs[0]["preuve"]) if pubs else s5.publish(engine, BATCH, cid)
            with s5.coherent_connection(engine) as cx:
                gold = s5.fingerprint_gold(cx, BATCH)
                cible = etat_crm(cx)
                verifier(gold == certificat["gold"] and cible == {d: gold["tables"][s] for s, d in s5.MAPPING},
                         "RQ-025 en échec après commit")
                integrite = s5._integrity(cx, LAYOUT, BATCH, target=True)
                verifier(not any(integrite.values()), "Orphelin CRM après commit")
                controle = [{"table_gold": s, "table_cible": d, "gold": gold["tables"][s],
                             "cible": cible[d], "ecart": 0} for s, d in s5.MAPPING]
                lignes = s5.rows(cx, """SELECT h.id,h.table_cible,h.nb_testees,h.nb_echecs FROM dq.dq_history h
                                        JOIN (SELECT MAX(id) id FROM dq.dq_history WHERE batch_id=:b AND couche='CRM'
                                        AND rule_id='RQ-025' GROUP BY table_cible) m ON m.id=h.id""", {"b": BATCH})
                verifier({m["table_cible"]: (m["nb_testees"], m["nb_echecs"]) for m in lignes}
                         == {d: (v["lignes"], 0) for d, v in cible.items()}, "Historique RQ-025 incohérent")
            preuve = {**journal, "reconciliation_apres_commit": controle, "integrite_cible": integrite,
                      "historique_rq025": lignes, "verifie_le": datetime.now(timezone.utc).isoformat()}
            write_report(ROOT / "reports/S6_publication_reelle.json", preuve)
            return preuve
        finally:
            verrou.execute(text("SELECT RELEASE_LOCK('s6_publication')"))


if __name__ == "__main__":
    source = URL.create("mysql+pymysql", username=os.environ.get("S6_CANDIDAT_USER", "root"),
                        password=os.environ["S6_CANDIDAT_PASSWORD"], host=os.environ["S6_CANDIDAT_HOST"])
    print(publier(create_engine(database_url()), create_engine(source))["publication_id"])
