"""Construit et mesure le candidat D-28 à D-31 sur une copie isolée de MariaDB."""
import csv
import hashlib
import io
import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile

from sqlalchemy import create_engine, text

import s4_rq019 as rq
import s5_controles as qc
import s5_engineering as s5
from runtime_config import database_url

ROOT = Path(__file__).resolve().parents[1]
REGISTRE = "livrables/preuves/S6_dossier_identites_Ruth.csv"
# Arbitrage D-28 à D-31 du commit 239b230 (LF, BOM conservé).
REGISTRE_SHA = "55af34f7e7fd6d9c75e2452fd370d204d2ba22c7f726526c4224a09cdb1167be"


def lire_json(nom):
    return json.loads((ROOT / "reports" / nom).read_text(encoding="utf-8"))


def arbitrage(plan):
    contenu = (ROOT / REGISTRE).read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(contenu).hexdigest() != REGISTRE_SHA:
        raise ValueError("Le registre ne correspond pas à l'arbitrage D-28 à D-31")
    dossiers = []
    couverts = set()
    for ligne in csv.DictReader(io.StringIO(contenu.decode("utf-8-sig")), delimiter=";"):
        if ligne["famille"] != "exclus_377":
            continue
        cli = tuple(sorted(ligne["cli"].split(" | ")))
        if couverts.intersection(cli):
            raise ValueError("CLI répété dans le registre")
        couverts.update(cli)
        action = "QUARANTAINE"
        if ligne["decision_owner"] == "ACCEPTE":
            action = {"FUSION_PROPOSEE": "FUSION", "SEPARATION_PROPOSEE": "SEPARATION"}[ligne["recommandation"]]
        dossiers.append({"id": ligne["id"], "cli": cli, "action": action,
                         "sources": sorted(ligne["sources"].split(" | "))})
    if couverts != set(plan["excluded_cli"]):
        raise ValueError("Les CLI du registre diffèrent des exclusions en base")
    return dossiers


def survie(groupe):
    """D-15 : fréquence, complétude du nom, priorité CRM puis ordre stable."""
    def choisir(valeurs, complet=False):
        if not valeurs:
            return None
        effectifs = Counter(v for v, _ in valeurs)
        return min(valeurs, key=lambda p: (-effectifs[p[0]], -len(p[0]) if complet else 0,
                                            p[1] != "crm", p[0]))[0]

    def champ(nom, motif=None, complet=False):
        return choisir([(r[nom], r["source_systeme"]) for r in groupe if r[nom] is not None
                        and (motif is None or re.fullmatch(motif, r[nom]))], complet)

    nom = champ("identite_normalisee", complet=True)
    prenom = champ("prenom_normalise", complet=True)
    # Le bloc postal vient d'une seule source. La clé de tri supporte les NULL.
    champs = ("cp", "ville_normalisee", "pays_iso")
    bloc = choisir([(tuple((r[k] is not None, r[k] or "") for k in champs), r["source_systeme"])
                    for r in groupe])
    cp, ville, pays = [v if present else None for present, v in bloc]
    return {"nom_reference": " ".join(v for v in (nom, prenom) if v),
            "date_naissance": champ("date_naissance"), "cp": cp, "ville": ville, "pays_iso": pays,
            "telephone": champ("telephone_normalise", r"0[1-9]\d{8}|\+\d{8,15}"),
            "email": champ("email_normalise", r"[^@\s]+@[^@\s]+\.[a-z]{2,}")}


def appliquer_decisions(plan, dossiers, reference, silver):
    par_cli = defaultdict(list)
    for x in reference["xref_identifiants"]:
        par_cli[x["cli_id"]].append(silver[x["silver_row_id"]])
    separes = {}
    exclus = set()
    for d in dossiers:
        groupe = [r for cli in d["cli"] for r in par_cli[cli]]
        if sorted(r["source_systeme"] + ":" + r["source_id"] for r in groupe) != d["sources"]:
            raise ValueError("Sources différentes du registre : " + d["id"])
        if d["action"] == "QUARANTAINE":
            exclus.update(d["cli"])
        elif d["action"] == "FUSION":
            gagnant = min(d["cli"])
            plan["mapping"].update(dict.fromkeys(d["cli"], gagnant))
            plan["survivors"][gagnant] = survie(groupe)
        else:
            separes[d["cli"]] = d["id"]
    exceptions = {(g["scope"], g["signature_sha256"], tuple(sorted(g["cli"]))): separes[tuple(sorted(g["cli"]))]
                  for g in plan["classifications"] if tuple(sorted(g["cli"])) in separes}
    if set(exceptions.values()) != set(separes.values()):
        raise ValueError("Séparation sans signature S4")
    plan["excluded_cli"] = sorted(exclus)
    return exceptions


def mesurer_collisions(populations, exceptions):
    mesures, details = {}, []
    for scope, (groupes, exclus) in populations.items():
        brutes = echecs = 0
        for valeur, cli in groupes.items():
            if len(cli) <= 1:
                continue
            brutes += 1
            signature = s5.digest(valeur)
            dossier = exceptions.get((scope, signature, tuple(sorted(cli))))
            echecs += dossier is None
            details.append({"population": scope, "signature_sha256": signature, "cli": sorted(cli),
                            "dossier_D29": dossier})
        mesures[scope] = {"nb_testees": len(groupes), "nb_echecs": echecs, "lignes_exclues": exclus,
                          "collisions_brutes": brutes, "collisions_justifiees": brutes - echecs,
                          "taux": 100 * (len(groupes) - echecs) / len(groupes) if groupes else None}
    return mesures, details


def cle_rejet(r):
    return r["entite"], r["source_systeme"], r["bronze_row_id"]


def construire(cx, plan, dossiers):
    reference = {t: rq._read(cx, "dq", "rq019_reference_" + t) for t in rq.TABLES}
    silver = {r["silver_row_id"]: r for r in rq._read(cx, "silver", "client")}
    if s5.digest(sorted(silver.values(), key=lambda r: r["silver_row_id"])) != plan["silver_sha256"]:
        raise ValueError("Contenu Silver différent du périmètre arbitré")
    exceptions = appliquer_decisions(plan, dossiers, reference, silver)
    cible, rejets = rq._target(reference, plan, rq.BATCH)
    rq._validate_target(cible, rejets, reference)
    # Seuls les rejets RQ-019 de l'application S4 sont révisables.
    anciens = s5.rows(cx, """SELECT * FROM dq.rejets WHERE batch_id=:b AND rule_id='RQ-019'
                              AND porte='G' AND LEFT(motif,9)='RQ019_V1_'""", {"b": rq.BATCH})
    restant = {cle_rejet(r) for r in rejets}
    precedents = {cle_rejet(r) for r in anciens}
    if len(anciens) != len(precedents) or not restant <= precedents:
        raise ValueError("Rejets de référence incohérents")
    leves = [{"id": r["id"]} for r in anciens if cle_rejet(r) not in restant]
    if leves:
        cx.execute(text("DELETE FROM dq.rejets WHERE id=:id"), leves)
    for t in reversed(rq.TABLES):
        cx.execute(text("DELETE FROM " + s5.table("gold", t)))
    for t in rq.TABLES:
        rq._insert(cx, "gold", t, cible[t])
    return exceptions


def mesurer(cx, dossiers, exceptions):
    mesures, conservation = qc.collect(cx, rq.BATCH)
    silver = rq._read(cx, "silver", "client")
    xrefs = rq._read(cx, "gold", "xref_identifiants")
    clients = rq._read(cx, "gold", "client_unique")
    rq019, collisions = mesurer_collisions(rq.signatures(silver, xrefs, clients), exceptions)
    attendues = {(s.split(":", 1)[0], s.split(":", 1)[1]) for d in dossiers
                 if d["action"] == "QUARANTAINE" for s in d["sources"]}
    toutes = {rq.key(r) for r in silver}
    presentes = {rq.key(r) for r in xrefs}
    fuites = presentes & attendues
    manquantes = (toutes - attendues) - presentes
    surplus = presentes - toutes
    for m in mesures:
        if m["rule_id"] == "RQ-019":
            m.update(rq019[m["table_logique"]])
            m["population"] = "Signatures distinctes. Seuls les groupes exacts approuvés en D-29 justifient une collision."
        if m["rule_id"] == "RQ-023" and m["table_logique"] == "silver_xref_gold":
            # Les contrôles xref_crm, xref_cif et client_unique vérifient indépendamment les clés techniques.
            m.pop("requete", None)
            m.update(nb_testees=len(silver), nb_echecs=len(fuites | manquantes | surplus),
                     exclusions_rq019_justifiees=len(attendues - presentes),
                     population="Sources Silver du lot comparées aux xrefs Gold et aux sources en quarantaine D-30.")
            m["taux"] = 100 * (1 - m["nb_echecs"] / len(silver))
    # Les rattachements sont lus dans les tables réelles, également pour les contrats à deux rôles.
    bloquees = {i for d in dossiers if d["action"] == "QUARANTAINE" for i in d["cli"]}
    contrats_ref = rq._read(cx, "dq", "rq019_reference_contrat_certifie")
    contrats_exclus = {c["contrat_id"] for c in contrats_ref if c["cli_souscripteur"] in bloquees
                       or c["cli_assure"] in bloquees}
    sinistres_exclus = {r["sinistre_id"] for r in rq._read(cx, "dq", "rq019_reference_sinistre_certifie")
                        if r["contrat_id"] in contrats_exclus}
    contrats = rq._read(cx, "gold", "contrat_certifie")
    sinistres = rq._read(cx, "gold", "sinistre_certifie")
    quarantaine = {"sources_refusees": len(attendues), "sources_refusees_presentes": len(fuites),
                   "sources_attendues_absentes": len(manquantes), "sources_inconnues": len(surplus),
                   "cli_refuses_presents": len(bloquees & {r["cli_id"] for r in clients}),
                   "contrats_refuses_presents": sum(c["contrat_id"] in contrats_exclus or
                       c["cli_souscripteur"] in bloquees or c["cli_assure"] in bloquees for c in contrats),
                   "sinistres_refuses_presents": sum(s["sinistre_id"] in sinistres_exclus or
                       s["contrat_id"] in contrats_exclus for s in sinistres)}
    return mesures, conservation, collisions, quarantaine, {
        "client": len(attendues), "contrat": len(contrats_exclus), "sinistre": len(sinistres_exclus)}


def run(engine):
    historique = lire_json("S4_RQ019_resolution.json")
    certificat = lire_json("S5_certificat_final.json")
    config = s5.digest({"version": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                        "arbitrage": REGISTRE_SHA, "reference": historique["plan"]["sha256"]})
    with s5.coherent_connection(engine) as cx:
        if cx.execute(text("SELECT @@hostname")).scalar_one() != "dq-s6-candidat" or cx.execute(text(
                "SELECT COUNT(*) FROM information_schema.schemata WHERE schema_name='crm_cible'")).scalar_one():
            raise ValueError("Exécution réservée à la copie isolée dq-s6-candidat, sans crm_cible")
        qc._assert_single_batch(cx, rq.BATCH)
        etat = rq._read(cx, "dq", "rq019_etat")
        if len(etat) != 1 or etat[0]["batch_id"] != rq.BATCH or etat[0]["etat"] != "APPLIQUE":
            raise ValueError("Référence S4 absente")
        plan = json.loads(etat[0]["plan_json"])
        if s5.digest({k: v for k, v in plan.items() if k != "sha256"}) != historique["plan"]["sha256"]:
            raise ValueError("Plan S4 différent de la référence")
        dossiers = arbitrage(plan)
        manifeste = rq._read(cx, "dq", "s4_manifeste")[0]
        rejeu = manifeste["etat"] == "CANDIDAT_S6" and manifeste["configuration_sha256"] == config
        if manifeste["configuration_sha256"] == historique["configuration_sha256"]:
            if s5.fingerprint_gold(cx, rq.BATCH)["sha256"] != certificat["gold"]["sha256"]:
                raise ValueError("Gold de départ différent du contenu certifié S5")
            if s5._history(cx, rq.BATCH, s5.Layout())["sha256"] != certificat["history_sha256"]:
                raise ValueError("Historique de départ différent du contenu certifié S5")
        elif not rejeu:
            raise ValueError("Configuration de départ inconnue")
        rq._verify_reference(cx, json.loads(etat[0]["reference_json"]), "dq")
        exceptions = construire(cx, plan, dossiers)
        cx.execute(text("""UPDATE dq.s4_manifeste SET configuration_sha256=:cfg, etat='CANDIDAT_S6',
                           accepte=0 WHERE batch_id=:b"""), {"cfg": config, "b": rq.BATCH})
        mesures, conservation, collisions, quarantaine, restants = mesurer(cx, dossiers, exceptions)
        if not rejeu:
            cx.execute(text("""INSERT INTO dq.dq_history
                (batch_id,couche,rule_id,table_cible,nb_testees,nb_echecs)
                VALUES (:batch_id,:couche,:rule_id,:table_logique,:nb_testees,:nb_echecs)"""),
                [dict(m, batch_id=rq.BATCH) for m in mesures])
        history = s5._history(cx, rq.BATCH, s5.Layout())
        dernieres = {(m["couche"], m["rule_id"], m["table_logique"]): m for m in history["mesures"]}
        for m in mesures:
            precedente = dernieres[m["couche"], m["rule_id"], m["table_logique"]]
            if (m["nb_testees"], m["nb_echecs"]) != (precedente["nb_testees"], precedente["nb_echecs"]):
                raise ValueError("Les mesures du rejeu diffèrent de l'historique S6")
            m["mesure_id"] = precedente["id"]
        attendus = {(m["couche"], m["rule_id"], m["table_logique"]) for m in certificat["couverture"]}
        actives = qc.expected_scopes(cx, rq.BATCH, s5.Layout(), s5._catalogue(cx, s5.Layout()))
        attendus.update((m["couche"], m["rule_id"], m["table_logique"]) for m in actives)
        par_cle = {(m["couche"], m["rule_id"], m["table_logique"]): m for m in mesures}
        echecs = [cle for cle in sorted(attendus) if cle not in par_cle or not par_cle[cle]["nb_testees"]
                  or par_cle[cle]["nb_echecs"] != 0]
        ecarts = any(r["ecart_bronze_silver"] or r["ecart_silver_gold"] for r in conservation)
        conforme = not (echecs or ecarts or any(v for k, v in quarantaine.items() if k != "sources_refusees"))
        avant = historique["application"]["bilan"]["nouveaux_rejets"]
        return {"batch_id": rq.BATCH, "configuration_sha256": config, "registre_sha256": REGISTRE_SHA,
                "reference_certificat_S5": certificat["certificat_id"], "mesure_le": datetime.now(timezone.utc).isoformat(),
                "statut": "A_SOUMETTRE_AU_DATA_OWNER" if conforme else "BLOQUE",
                "publication": False, "RQ-025": "Différée jusqu’à la publication",
                "gold": s5.fingerprint_gold(cx, rq.BATCH), "xref": s5.fingerprint_table(cx, "gold", "xref_identifiants"),
                "historique_sha256": history["sha256"], "controle_quarantaine": quarantaine, "dependances_RQ019": {
                    k: {"avant": v, "maintenus": restants[k], "reintegres": v - restants[k]} for k, v in avant.items()},
                "collisions_RQ019": collisions, "conservation": conservation, "mesures": mesures,
                "controles_bloquants_attendus": len(attendus), "controles_bloquants_en_echec": echecs}


if __name__ == "__main__":
    rapport = run(create_engine(database_url()))
    destination = ROOT / "reports/S6_controle_candidat.json"
    with NamedTemporaryFile("w", dir=destination.parent, encoding="utf-8", delete=False) as f:
        json.dump(rapport, f, ensure_ascii=False, indent=2, default=str)
        f.write("\n")
    Path(f.name).replace(destination)
    print(rapport["statut"], rapport["dependances_RQ019"], flush=True)
    raise SystemExit(0 if rapport["statut"] == "A_SOUMETTRE_AU_DATA_OWNER" else 1)
