# Instruction des réserves RQ-019 : Data Steward

Groupe G02 · lot `L-2026-10-01` · configuration `59628e7756fc09172c20d08a8cb00aa57defdc1f96f04b9e7aae5780b8156d33`
Steward : Firdaouss · Data Owner : Ruth · Ingénieure qualité : Iliana · Date : 19/12/2026 · Échéance du dossier : 20/12/2026

## 1. Objet

Le GO du 12/11/2026 couvre le seul périmètre certifié. Deux réserves restent ouvertes (D-24, D-26, dossier go/no-go §4) :

- les **377 CLI exclus** par RQ-019, avec 396 identifiants source, 337 contrats et 332 sinistres hors publication ;
- les **23 consolidations techniques** publiées sans confirmation humaine.

Le rôle du Steward est de rassembler les preuves et de recommander. Il ne décide pas : chaque dossier porte `decision_owner = EN_ATTENTE`. Rien n'a été modifié dans Gold, le CRM ou le certificat.

## 2. Méthode

Le script `pipelines/s6_steward_instruction.py` lit en lecture seule `reports/S4_RQ019_resolution.json` et les dossiers Steward S4 (paires et signatures). Pour chaque groupe RQ-019, il retrouve le dossier S4 portant **exactement les mêmes identifiants source**. Les 372 groupes sont tous rapprochés. Les groupes qui partagent un CLI sont ensuite réunis en un seul dossier, ce qui donne **188 dossiers pour les 377 CLI** et 23 pour les consolidations. Chaque CLI apparaît dans un seul dossier.

Les preuves comparées sont celles que S4 a calculées sur les valeurs réelles : attributs concordants, attributs en conflit, contacts valides partagés et labels de l'enseignant.

| Recommandation | Critère |
|---|---|
| **Fusion proposée** | Même nom, prénom, date de naissance, CP et adresse, au moins un téléphone ou courriel valide partagé, aucun contact divergent ; ou label enseignant positif |
| **Séparation proposée** | Date de naissance ou pays différent sans contact partagé ; ou adresse et contacts différents sans contact partagé ; ou label négatif |
| **À arbitrer** | Tous les autres cas : preuves insuffisantes ou contradictoires |

Une consolidation est **confirmée** si l'identité concorde et qu'au moins un contact valide est partagé sans contact divergent. Sinon, elle est **à réexaminer**.

Commande de rejeu dans un dossier de sortie distinct pour préserver les décisions Owner : `python3 -I pipelines/s6_steward_instruction.py . "$(mktemp -d)"` · tests : `python3 -m unittest tests.test_s6_steward`

## 3. Résultats : 377 CLI exclus

| Recommandation | Dossiers | CLI | Motif principal |
|---|---:|---:|---|
| Fusion proposée | 109 | 218 | 107 dossiers : identité, CP et adresse identiques, contact partagé ; seul le libellé de commune diffère. 2 dossiers : label enseignant positif |
| Séparation proposée | 22 | 45 | 19 homonymes nés le même jour, sans adresse ni contact commun ; 3 pays différents |
| À arbitrer par Ruth | 57 | 114 | voir le détail ci-dessous |
| **Total** | **188** | **377** | |

Détail des 57 dossiers à arbitrer :

| Situation | Dossiers | Question pour le Data Owner |
|---|---:|---|
| Identité et adresse identiques, aucun contact partagé | 24 | Une adresse commune suffit-elle sans téléphone ni courriel commun ? |
| Date de naissance différente, mais téléphone ou courriel partagé | 17 | Faute de saisie, ou deux membres d'un même foyer ? |
| Contact partagé, mais l'autre contact diverge | 11 | Faut-il garder deux contacts pour une même personne ? |
| Adresse différente sans preuve de déménagement | 4 | Faut-il demander un historique d'adresse à la source ? |
| Pays différent, contacts partagés | 1 | Changement de résidence ou personnes distinctes ? |

## 4. Résultats : 23 consolidations publiées

| Recommandation | Dossiers | Motif |
|---|---:|---|
| Consolidation confirmée | 15 | Identité concordante et contact valide partagé ; l'écart d'adresse relève de la survie D-15 |
| À réexaminer par Ruth | 8 | 5 sans aucun contact partagé ; 3 avec un contact partagé et l'autre divergent |

Ces 23 CLI sont déjà dans le CRM. Défaire une consolidation impose un nouveau lot, contrôlé et certifié (D-23, D-25).

## 5. Ce qui est demandé à chacun

**Ruth, Data Owner** : remplir `decision_owner` (`ACCEPTE` ou `REFUSE`), la date et un commentaire dans `livrables/preuves/S6_dossier_identites_Ruth.csv`. Les dossiers à arbitrer sont en tête du fichier. Les décisions attendues sont proposées au §6.

**Iliana, ingénieure qualité** :

- garder hors publication tout dossier `A_ARBITRER`, `REFUSE` ou `EN_ATTENTE` ;
- n'intégrer au prochain lot que les dossiers acceptés ;
- remesurer RQ-019, RQ-023 et RQ-024, puis RQ-025 après publication ;
- produire un nouveau certificat, car le contenu Gold change (D-23).

**Firdaouss, Data Steward** : relancer les sources (CRM et CIF) pour les pièces manquantes des dossiers arbitrés « à compléter », puis mettre à jour ce dossier.

## 6. Propositions au Data Owner

| N° | Proposition | Justification |
|---|---|---|
| P-S6-01 | Accepter les 109 fusions proposées (218 CLI) en un seul lot, avec revue par échantillon. Le libellé de commune est repris du CP, selon le référentiel postal. | Cinq attributs d'identité concordent et au moins un contact valide est partagé. Les deux labels enseignant positifs suivent le même schéma. |
| P-S6-02 | Accepter les 22 séparations (45 CLI) et enregistrer ces paires comme « personnes distinctes confirmées », pour que RQ-019 ne les signale plus. | Une preuve les distingue : naissance, pays, ou adresse et contacts. Sans cet enregistrement, RQ-019 échouerait de nouveau. |
| P-S6-03 | Maintenir les 57 dossiers à arbitrer (114 CLI) en quarantaine et demander une pièce à la source. Aucune fusion ou séparation par défaut. | Les preuves sont insuffisantes ou contradictoires, conformément à D-19 et P-S5-03. |
| P-S6-04 | Confirmer les 15 consolidations prouvées ; pour les 8 autres, maintenir la publication sous réserve jusqu'à l'obtention d'une pièce. | Défaire une consolidation sans preuve contraire créerait un nouveau risque. |

## 7. Limites

- Les valeurs nominatives ne sont pas dans les rapports versionnés. La comparaison repose sur les concordances et les conflits calculés en S4 sur le lot.
- Le dépôt ne contient aucune pièce externe (pièce d'identité, historique d'adresse). Une recommandation n'est pas une preuve métier.
- Le nombre de contrats et de sinistres par CLI se lit dans `dq.rejets` (la requête est dans le JSON). Seuls les totaux 337 et 332 sont versionnés.

## 8. Fichiers

- `pipelines/s6_steward_instruction.py` : instruction reproductible, en lecture seule
- `reports/S6_steward_instruction.json` : 211 dossiers, contrôles de complétude, empreintes des entrées, critères et limites
- `livrables/preuves/S6_dossier_identites_Ruth.csv` : une ligne par dossier, avec les colonnes de décision à remplir
- `tests/test_s6_steward.py` : 9 tests (règles et complétude)

Arbitrage du 19/12/2026 sur les 377 CLI exclus : voir les décisions D-28 à D-31 dans le [journal des décisions](JOURNAL_DECISIONS.md) et les trois colonnes Owner du [registre](preuves/S6_dossier_identites_Ruth.csv). Le JSON conserve les propositions initiales du Steward.
