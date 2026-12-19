"""Instruction Data Steward des réserves RQ-019 (377 CLI exclus, 23 consolidations).

Lecture seule : le script lit les rapports S4 déjà versionnés et ne touche ni
à la base, ni à Gold, ni au CRM. Il produit une recommandation par groupe ;
la décision appartient au Data Owner.

Usage : python3 -I pipelines/s6_steward_instruction.py [racine_du_depot] [dossier_de_sortie]
"""
import csv
import glob
import hashlib
import json
import os
import sys
from collections import Counter, defaultdict
from datetime import date

RACINE = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), ".."))
REP = os.path.join(RACINE, "reports")
SORTIE = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else RACINE
PREUVES = os.path.join(SORTIE, "livrables", "preuves")
VERSION = "S6_STEWARD_V1"

IDENTITE_FORTE = {"date_naissance", "pays_iso", "nature_personne"}
LOCALISATION = {"adresse_normalisee", "cp"}
CONTACTS = {"telephone_normalise", "email_normalise"}

LIBELLES = {
    "FUSION_PROPOSEE": "Même personne : fusion proposée",
    "SEPARATION_PROPOSEE": "Personnes distinctes : maintien séparé proposé",
    "A_ARBITRER": "Preuves insuffisantes ou contradictoires : arbitrage Data Owner",
    "CONSOLIDATION_CONFIRMEE": "Consolidation confirmée par le Steward",
    "CONSOLIDATION_A_ARBITRER": "Consolidation à réexaminer : arbitrage Data Owner",
}


def sha256(chemin):
    """Empreinte du contenu versionné : fins de ligne normalisées (Windows/Linux)."""
    with open(chemin, "rb") as f:
        return hashlib.sha256(f.read().replace(b"\r\n", b"\n")).hexdigest()


def relatif(chemin):
    return os.path.relpath(chemin, RACINE).replace(os.sep, "/")


def unique(motif):
    trouves = sorted(glob.glob(os.path.join(REP, motif)))
    if len(trouves) != 1:
        raise SystemExit(f"Fichier attendu en un exemplaire : {motif} ({len(trouves)} trouvé(s))")
    return trouves[0]


def cle(source):
    return f'{source["source_systeme"]}:{source["source_id"]}'


def preuves_du_groupe(dossiers):
    """Fusionne les dossiers paires/signatures portant exactement sur les mêmes sources."""
    conflits = sorted({k for d in dossiers for k in d["conflits"]})
    concordances = sorted({k for d in dossiers for k in d["concordances"]} - set(conflits))
    partages = sorted({k for d in dossiers for k, v in d["contacts_valides_partages"].items() if v})
    labels = [l for d in dossiers for l in d["labels_enseignant"]]
    scores = [d["score_registre"] for d in dossiers if d.get("score_registre") is not None]
    return {
        "concordances": concordances,
        "conflits": conflits,
        "contacts_valides_partages": partages,
        "labels_enseignant": labels,
        "score_max": max(scores) if scores else None,
        "recommandation_s4": sorted({d["recommandation"] for d in dossiers}),
        "dossiers_s4": sorted(d["id"] for d in dossiers),
    }


def recommander_exclu(p):
    conflits, partages = set(p["conflits"]), set(p["contacts_valides_partages"])
    labels = p["labels_enseignant"]
    if labels and all(l.get("meme_personne") == 1 for l in labels):
        return "FUSION_PROPOSEE", "Label enseignant positif sur les sources ; attributs d'identité concordants."
    if labels and all(l.get("meme_personne") == 0 for l in labels):
        return "SEPARATION_PROPOSEE", "Label enseignant négatif : personnes distinctes."
    if labels:
        return "A_ARBITRER", "Labels enseignant contradictoires."
    if conflits & IDENTITE_FORTE:
        noms = ", ".join(sorted(conflits & IDENTITE_FORTE))
        if partages:
            return "A_ARBITRER", (f"Conflit sur {noms} mais contact valide partagé ({', '.join(sorted(partages))}) : "
                                  "faute de saisie ou deux personnes d'un même foyer ; pièce d'identité nécessaire.")
        return "SEPARATION_PROPOSEE", f"Conflit sur {noms} et aucun contact partagé."
    if conflits & LOCALISATION:
        if not partages and conflits & CONTACTS:
            return "SEPARATION_PROPOSEE", ("Adresse et contacts différents, aucun contact partagé : "
                                           "homonymes avec même date de naissance.")
        return "A_ARBITRER", ("Adresse différente sans preuve de déménagement"
                              + (f" ; contact partagé ({', '.join(sorted(partages))})" if partages else " ; aucun contact comparable")
                              + " : historique d'adresse nécessaire.")
    # Identité et adresse concordantes à partir d'ici.
    if partages and not (conflits & CONTACTS):
        reste = sorted(conflits)
        return "FUSION_PROPOSEE", ("Nom, prénom, date de naissance, CP et adresse identiques ; "
                                   f"contact valide partagé ({', '.join(sorted(partages))})"
                                   + (f" ; écart limité à {', '.join(reste)} (libellé de commune à confirmer par le CP)" if reste else "")
                                   + ".")
    if partages:
        return "A_ARBITRER", (f"Identité et adresse identiques, contact partagé ({', '.join(sorted(partages))}) "
                              f"mais autre contact divergent ({', '.join(sorted(conflits & CONTACTS))}).")
    return "A_ARBITRER", "Identité et adresse identiques mais aucun contact valide partagé pour confirmer."


def recommander_consolidation(p):
    conflits, partages = set(p["conflits"]), set(p["contacts_valides_partages"])
    if conflits & IDENTITE_FORTE:
        return "CONSOLIDATION_A_ARBITRER", "Conflit sur un attribut d'identité forte."
    if partages and not (conflits & CONTACTS):
        return "CONSOLIDATION_CONFIRMEE", (f"Identité concordante et contact valide partagé ({', '.join(sorted(partages))}) ; "
                                           "écart d'adresse à corriger par la survie (D-15).")
    if partages:
        return "CONSOLIDATION_A_ARBITRER", (f"Contact partagé ({', '.join(sorted(partages))}) mais autre contact divergent "
                                            f"({', '.join(sorted(conflits & CONTACTS))}) et adresse différente.")
    return "CONSOLIDATION_A_ARBITRER", "Identité concordante mais adresse différente et aucun contact partagé."


def main():
    f_csv = os.path.join(PREUVES, "S6_dossier_identites_Ruth.csv")
    if os.path.exists(f_csv):
        with open(f_csv, encoding="utf-8-sig", newline="") as f:
            for ligne in csv.DictReader(f, delimiter=";"):
                if (ligne["decision_owner"] != "EN_ATTENTE"
                        or ligne["date_decision"] or ligne["commentaire_owner"]):
                    raise SystemExit("Registre Owner renseigné. Rejouer dans un autre dossier de sortie.")
    f_res = os.path.join(REP, "S4_RQ019_resolution.json")
    f_sig = unique("S4_steward_signatures_*.json")
    f_pai = unique("S4_steward_paires_*.json")
    res = json.load(open(f_res, encoding="utf-8"))
    plan = res["plan"]
    dossiers = json.load(open(f_sig, encoding="utf-8"))["dossiers"] + json.load(open(f_pai, encoding="utf-8"))["dossiers"]
    par_sources = defaultdict(list)
    for d in dossiers:
        par_sources[frozenset(d["faits"])].append(d)

    exclus = set(plan["excluded_cli"])
    mapping = plan["mapping_modifie"]
    groupes, sans_preuve = [], []
    for c in plan["classifications"]:
        sources = frozenset(cle(s) for s in c["sources"])
        ds = par_sources.get(sources, [])
        if not ds:
            sans_preuve.append(c["cli"])
            continue
        p = preuves_du_groupe(ds)
        if c["decision"] == "INCERTITUDE_QUARANTAINE":
            reco, motif = recommander_exclu(p)
            famille = "exclus_377"
        else:
            reco, motif = recommander_consolidation(p)
            famille = "consolidations_23"
        survivant = sorted({mapping.get(x, x) for x in c["cli"]}) if famille == "consolidations_23" else None
        groupes.append({
            "id": f"G-{len(groupes) + 1:03d}",
            "famille": famille,
            "scope_signature": c["scope"],
            "cli": c["cli"],
            "cli_survivant": survivant[0] if survivant and len(survivant) == 1 else None,
            "sources": sorted(sources),
            "recommandation": reco,
            "libelle": LIBELLES[reco],
            "motif": motif,
            **p,
            "decision_owner": "EN_ATTENTE",
        })

    # Une même identité peut porter plusieurs signatures : on réunit les groupes
    # qui partagent un CLI en un seul dossier (une ligne par dossier pour Ruth).
    parent = {}

    def racine(a):
        parent.setdefault(a, a)
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for g in groupes:
        for x in g["cli"][1:]:
            parent[racine(x)] = racine(g["cli"][0])
    par_cas = defaultdict(list)
    for g in groupes:
        par_cas[(g["famille"], racine(g["cli"][0]))].append(g)

    cas = []
    for (famille, _), gs in sorted(par_cas.items(), key=lambda kv: (kv[0][0] != "exclus_377", min(kv[1][0]["cli"]))):
        recos = sorted({g["recommandation"] for g in gs})
        if len(recos) == 1:
            reco, motif = recos[0], " / ".join(sorted({g["motif"] for g in gs}))
        else:
            reco = "A_ARBITRER" if famille == "exclus_377" else "CONSOLIDATION_A_ARBITRER"
            motif = "Recommandations divergentes selon les signatures : " + ", ".join(recos)
        conflits = sorted({k for g in gs for k in g["conflits"]})
        cas.append({
            "id": f"{'Q' if famille == 'exclus_377' else 'C'}-{sum(c['famille'] == famille for c in cas) + 1:03d}",
            "famille": famille,
            "cli": sorted({x for g in gs for x in g["cli"]}),
            "cli_survivant": next((g["cli_survivant"] for g in gs if g["cli_survivant"]), None),
            "sources": sorted({x for g in gs for x in g["sources"]}),
            "signatures": sorted(g["scope_signature"] for g in gs),
            "groupes_rq019": [g["id"] for g in gs],
            "recommandation": reco,
            "libelle": LIBELLES[reco],
            "motif": motif,
            "concordances": sorted({k for g in gs for k in g["concordances"]} - set(conflits)),
            "conflits": conflits,
            "contacts_valides_partages": sorted({k for g in gs for k in g["contacts_valides_partages"]}),
            "labels_enseignant": [l for g in gs for l in g["labels_enseignant"]],
            "score_max": max((g["score_max"] for g in gs if g["score_max"] is not None), default=None),
            "decision_owner": "EN_ATTENTE",
        })

    cli_couverts = {x for c in cas if c["famille"] == "exclus_377" for x in c["cli"]}
    cli_multi = Counter(x for c in cas for x in c["cli"])
    controles = {
        "groupes_sans_dossier_s4": len(sans_preuve),
        "groupes_rq019_instruits": len(groupes),
        "cli_exclus_attendus": len(exclus),
        "cli_exclus_instruits": len(cli_couverts & exclus),
        "cli_exclus_hors_instruction": sorted(exclus - cli_couverts),
        "cli_instruits_hors_exclus": sorted(cli_couverts - exclus),
        "cli_dans_plusieurs_dossiers": sorted(x for x, n in cli_multi.items() if n > 1),
        "consolidations_attendues": len(plan["merges"]),
        "consolidations_instruites": sum(c["famille"] == "consolidations_23" for c in cas),
    }
    controles["complet"] = (not sans_preuve and controles["cli_exclus_instruits"] == len(exclus)
                            and not controles["cli_instruits_hors_exclus"]
                            and not controles["cli_dans_plusieurs_dossiers"]
                            and controles["consolidations_instruites"] == controles["consolidations_attendues"])

    bilan = {}
    for fam in ("exclus_377", "consolidations_23"):
        cs = [c for c in cas if c["famille"] == fam]
        bilan[fam] = {
            "dossiers": len(cs),
            "cli": sum(len(c["cli"]) for c in cs),
            "par_recommandation": {k: {"dossiers": sum(c["recommandation"] == k for c in cs),
                                       "cli": sum(len(c["cli"]) for c in cs if c["recommandation"] == k)}
                                   for k in sorted({c["recommandation"] for c in cs})},
        }

    sortie = {
        "format": VERSION,
        "batch_id": res["batch_id"],
        "configuration_sha256": plan["configuration_sha256"],
        "date_instruction": date.today().isoformat(),
        "role": "Data Steward (Firdaouss) ; décision : Data Owner (Ruth)",
        "statut": "INSTRUCTION_REALISEE_DECISIONS_OWNER_EN_ATTENTE",
        "publication_modifiee": False,
        "entrees_sha256": {relatif(f): sha256(f) for f in (f_res, f_sig, f_pai)},
        "criteres": {
            "identite_forte": sorted(IDENTITE_FORTE),
            "localisation": sorted(LOCALISATION),
            "contacts": sorted(CONTACTS),
            "FUSION_PROPOSEE": "label positif, ou identité forte + CP + adresse concordants et au moins un contact valide partagé, sans contact divergent",
            "SEPARATION_PROPOSEE": "label négatif, ou conflit d'identité forte sans contact partagé, ou adresse et contacts différents sans contact partagé",
            "A_ARBITRER": "tous les autres cas : preuves insuffisantes ou contradictoires",
            "CONSOLIDATION_CONFIRMEE": "identité concordante et contact valide partagé, sans contact divergent",
        },
        "limites": [
            "Les valeurs nominatives ne sont pas dans les rapports versionnés : la comparaison repose sur les concordances et conflits calculés en S4 sur les valeurs réelles du lot.",
            "Aucune pièce justificative externe (pièce d'identité, historique d'adresse) n'est disponible dans le dépôt ; une recommandation n'est pas une preuve métier.",
            "Le nombre de contrats et sinistres par CLI se lit dans dq.rejets (requête fournie) ; seuls les totaux 337 et 332 sont versionnés.",
            "Une séparation confirmée reste signalée par RQ-019 (même signature sur deux CLI) : le Data Owner doit enregistrer ces paires comme personnes distinctes confirmées pour la règle.",
        ],
        "requete_dependances": ("SELECT r.entite, COUNT(*) FROM dq.rejets r WHERE r.batch_id='L-2026-10-01' "
                                "AND r.rule_id='RQ-019' AND r.cli_id IN (:cli) GROUP BY r.entite"),
        "controles": controles,
        "bilan": bilan,
        "dossiers": cas,
        "groupes_rq019": groupes,
    }

    os.makedirs(PREUVES, exist_ok=True)
    os.makedirs(os.path.join(SORTIE, "reports"), exist_ok=True)
    f_json = os.path.join(SORTIE, "reports", "S6_steward_instruction.json")
    with open(f_json, "w", encoding="utf-8") as f:
        json.dump(sortie, f, ensure_ascii=False, indent=1)

    colonnes = ["id", "famille", "cli", "cli_survivant", "sources", "signatures", "recommandation", "libelle", "motif",
                "concordances", "conflits", "contacts_valides_partages", "score_max",
                "decision_owner", "date_decision", "commentaire_owner"]
    ordre = {"A_ARBITRER": 0, "CONSOLIDATION_A_ARBITRER": 0, "SEPARATION_PROPOSEE": 1,
             "FUSION_PROPOSEE": 2, "CONSOLIDATION_CONFIRMEE": 3}
    with open(f_csv, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(colonnes)
        for g in sorted(cas, key=lambda g: (g["famille"] != "exclus_377", ordre[g["recommandation"]], g["id"])):
            w.writerow([" | ".join(x) if isinstance(x, list) else ("" if x is None else x)
                        for x in (g.get(c, "") for c in colonnes)])

    print(json.dumps({"controles": controles,
                      "bilan": {k: v["par_recommandation"] for k, v in bilan.items()},
                      "fichiers": [f_json, f_csv]},
                     ensure_ascii=False, indent=1))
    if not controles["complet"]:
        raise SystemExit("Instruction incomplète : voir controles.")


if __name__ == "__main__":
    main()
