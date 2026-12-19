# Contrôle du candidat S6 du 19 décembre 2026

**Avis de l’ingénieure qualité — candidat à soumettre au Data Owner.** Les 59 contrôles bloquants sur 59 atteignent 100 % sur le lot `L-2026-10-01` après application des décisions D-28 à D-31. La publication S6 reste soumise à l’approbation du contenu par Ruth et à l’émission du certificat correspondant. RQ-025 interviendra lors de la copie vers le CRM, puis après commit.

## Périmètre mesuré

Les 109 fusions donnent 109 identités à partir de 218 CLI. Les 20 séparations conservent 40 CLI. Le candidat compte donc **149 clients supplémentaires**. Les 119 CLI refusés dans 59 dossiers restent en quarantaine. Le contrôle par identifiant source couvre aussi le cas où une source refusée réapparaîtrait sous un autre CLI.

| Population | Hors publication en S5 pour RQ-019 | Réintégrée dans le candidat | Toujours exclue pour RQ-019 |
|---|---:|---:|---:|
| Identifiants source | 396 | 268 | 128 |
| Contrats | 337 | 232 | 105 |
| Sinistres | 332 | 230 | 102 |

Les rattachements proviennent des deux rôles du contrat (souscripteur et assuré), puis du contrat référencé par chaque sinistre. Aucun des 119 CLI, des 128 identifiants source, des 105 contrats et des 102 sinistres à exclure ne figure dans le candidat. Les rejets pour les autres motifs sont conservés. Les 23 consolidations de S5 conservent leur état de revue.

| Table | Périmètre S5 | Candidat S6 |
|---|---:|---:|
| `gold.client_unique` | 120 673 | 120 822 |
| `gold.xref_identifiants` | 139 160 | 139 428 |
| `gold.contrat_certifie` | 95 822 | 96 054 |
| `gold.sinistre_certifie` | 88 824 | 89 054 |

## Contrôles d’identité, de traçabilité et de conservation

| Population RQ-019 | Signatures testées | Collisions brutes | Justifiées par D-29 | Inexpliquées |
|---|---:|---:|---:|---:|
| Identités de personnes physiques | 117 890 | 20 | 20 | 0 |
| Identités de personnes morales | 4 059 | 0 | 0 | 0 |
| Nom, CP, naissance et téléphone | 104 537 | 0 | 0 | 0 |
| Nom et courriel | 92 423 | 0 | 0 | 0 |

Chaque justification D-29 est limitée à la population, à l’empreinte de la signature et aux CLI exacts du dossier. RQ-023 relève zéro échec sur les dix populations Silver et Gold. RQ-024 relève zéro écart entre Bronze, Silver et les rejets sur les quatre populations. Le bilan complémentaire de conservation Silver–Gold est également équilibré. Les avertissements restent visibles, notamment 5 194 téléphones absents (RQ-003) et 1 557 statuts à revoir (RQ-016) sur 48 396 souscripteurs Gold.

## Preuves et rejeu

Le [rapport de contrôle](../reports/S6_controle_candidat.json) réunit les 74 mesures, les identifiants de leur historique SQL, la liste des collisions et les empreintes du registre, de la configuration, des tables Gold et de l’historique. Le [registre Owner](preuves/S6_dossier_identites_Ruth.csv) porte les décisions appliquées. Le contenu à approuver a pour empreinte Gold `ae728f3b5b413d683c79b0cbf52de98caf4301224ccb69704bd4de6222ec2c62`.

Le traitement s’exécute sur une copie cohérente des schémas `crm`, `cif`, `bronze`, `silver`, `gold` et `dq` du lot certifié S5, incluant les références `dq.rq019_reference_*`. L’instance de travail créée pour ce contrôle est le conteneur `dq_s6_candidat`, de nom d’hôte MariaDB `dq-s6-candidat`. La copie contient le candidat et son historique. Les tables opérationnelles du projet restent celles de S5.

Depuis un environnement Python du projet ayant accès à cette copie, renseigner la connexion locale via `pipelines/runtime_config.py`, puis exécuter :

```bash
python pipelines/s6_candidat.py
python -m unittest discover -s tests -p 'test_s6*.py'
```

Le traitement vérifie les références S4 et le registre, construit les tables, remesure les contrôles et enregistre le candidat et ses mesures en une transaction. Le rejeu du 19/12/2026 a reproduit les empreintes des tables Gold, les 74 mesures et leurs identifiants SQL. Seul l’horodatage d’exécution du rapport a changé. Les 46 tests du projet passent dans l’environnement Jupyter.

Dans l’environnement WSL utilisé pour cette exécution, les dépendances Python et le code de ce contrôle sont disponibles dans `dq_jupyter`. Pour rejouer la version exécutée sur la copie existante depuis Bash, la commande suivante transmet le secret de la copie par l’entrée standard. Les mesures sont dans `dq_s6_candidat`, table `dq.dq_history`, lignes 613 à 686.

```bash
set -o pipefail
docker.exe exec dq_s6_candidat printenv MARIADB_ROOT_PASSWORD |
  docker.exe exec -i -e DQ_DB_HOST=dq_s6_candidat dq_jupyter sh -c '
    IFS= read -r MARIADB_ROOT_PASSWORD
    export MARIADB_ROOT_PASSWORD
    exec python /tmp/s6-controle/pipelines/s6_candidat.py
  '
```

## Certification et publication du 19 décembre 2026

Iliana a appliqué la [validation D-32](../reports/S6_VALIDATION_DATA_OWNER.json) sur l’instance opérationnelle `dq_mariadb`. Les 74 mesures recalculées correspondent au rapport approuvé. Le [certificat S6-ce8552482dd0fc1c2eaeb32914a](../reports/S6_certificat_final.json) lie le lot, la configuration, les empreintes Gold et historique et les 59 contrôles bloquants conformes. Sa décision SQL est **GO**.

Le [journal de la publication af10adca115446149972656ab5afbd4d](../reports/S6_publication_reelle.json) contient les empreintes des trois tables avant chargement et les deux rapprochements RQ-025. Le chargement de `crm_cible` a été validé en une transaction. La relecture après commit a donné les résultats suivants.

| Table CRM | Lignes | Écarts RQ-025 avant / après commit | Mesure SQL |
|---|---:|---:|---:|
| `client` | 120 822 | 0 / 0 | 687 |
| `contrat` | 96 054 | 0 / 0 | 688 |
| `sinistre` | 89 054 | 0 / 0 | 689 |

Les trois contrôles de relations en cible donnent zéro orphelin. Une requête complémentaire après commit a croisé les CLI refusés du registre avec les rattachements de référence et les tables publiées. Aucun des 119 CLI refusés, de leurs 128 identifiants source, des 105 contrats et des 102 sinistres exclus ne se retrouve dans le CRM.

Le [traitement de publication](../pipelines/s6_publication.py) utilise la connexion opérationnelle de `runtime_config.py` et lit la copie approuvée avec `S6_CANDIDAT_HOST` et `S6_CANDIDAT_PASSWORD`. Le rejeu d’une publication enregistrée vérifie de nouveau le contenu de la cible. La sauvegarde SQL de Gold, de la qualité et du CRM S5 prise avant cette opération est conservée localement dans `etats/`.
