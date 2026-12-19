# Journal des décisions

Groupe G02 · lot `L-2026-10-01` · date de référence : 01/10/2026.

Le journal rassemble les décisions sur les règles, les seuils, les transformations et la publication. Les propositions du Data Steward alimentent l’arbitrage du Data Owner. Les dates et références distinguent le refus de la première configuration de l’approbation du périmètre publié.

## 1. Règles et conventions — S3, 31/10/2026

Data Owner : Firdaouss. Les résultats S2 de référence figurent dans `S2_regles_great_expectations.md` ; les propositions P-S2-01 à P-S2-05 sont closes par D-08.

| N° | Règle ou objet | Décision | Justification chiffrée et preuve | Rôle décideur | Alternative écartée |
|---|---|---|---|---|---|
| D-01 | Mesures S2, US-10/15 | Demander une mesure par population métier, avec règle identifiée, clés métier et historique, avant validation des seuils. Clôture : D-08. | RQ-002 porte sur les souscripteurs personnes physiques évaluables : 301 mineurs sur 91 875. Preuve : `../reports/S2_analyse_reference.json`. | Data Owner | Valider un seuil à partir d’une population mêlant cas évaluables et non évaluables. |
| D-02 | RQ-013, assuré égal à 0 | Conserver 0 dans Bronze ; le remplacer par NULL dans Silver, car il signifie « pas d’assuré distinct ». Maintenir la règle bloquante à 100 %. | Sur 100 000 contrats, 40 000 sentinelles expliquent le passage de 40 300 références absentes apparentes à 300 anomalies. Preuve : `../notebooks/S3_g02.ipynb`. | Data Owner, sur proposition du Steward | Considérer les 40 000 sentinelles comme des clients manquants. |
| D-03 | RQ-015, prospect avec contrat | Requalifier en Silver les prospects qui détiennent un contrat comme souscripteurs, après normalisation des libellés. | 487 cas sur 20 978 prospects normalisés ; 479 avec le seul libellé exact `prospect`. Preuve : `../notebooks/S3_g02.ipynb`. | Data Owner, sur proposition du Steward | Écarter des contrats réels pour conserver un statut déclaratif. |
| D-04 | RQ-016, souscripteur sans contrat | Maintenir un avertissement à 98 %. Ne pas reclasser automatiquement en prospect ; calculer le statut Gold à partir des contrats. | 990 cas après normalisation sur 49 978 souscripteurs, soit 98,02 % de conformité. Preuve : `../notebooks/S3_g02.ipynb`. | Data Owner | Assimiler absence de contrat dans l’extraction et absence de relation client. |
| D-05 | RQ-018, date métier | Utiliser la date du lot comme paramètre commun : 01/10/2026. | Les trois définitions sont comparées à la même date. Preuve : `../reports/S1_US09_reference.json`. | Data Owner | Comparer des chiffres calculés à des dates différentes. |
| D-06 | RQ-018, définition CD-001 | Retenir un contrat en cours à la date de référence et une dernière cotisation depuis trois mois calendaires. Une cotisation absente n’est pas à jour. | Au 01/10/2026, cotisation depuis le 01/07/2026 inclus : 38 049 clients en Bronze avec la définition commune. Preuve : `../queries/S3_US14_client_actif.sql`. | Data Owner | Conserver trois définitions concurrentes : 50 508, 44 116 et 38 049 clients en Bronze. |
| D-07 | Sévérité des contrôles | Fermer la porte sur un échec bloquant ; tracer les avertissements sans les rendre bloquants. | Catalogue : 19 règles bloquantes et 6 avertissements. RQ-001 : 800 échecs sur 100 000 ; RQ-003 : 88 % sur ses souscripteurs testés. Preuve : `../initdb/02_dq_regles.sql`. | Data Owner | Bloquer toute la chaîne pour chaque avertissement. |
| D-08 | Seuils S2 et âge | Valider les propositions S2 : bloquantes à 100 %, RQ-003/RQ-005 en avertissement à 98 %. Calculer l’âge au début du contrat pour les personnes physiques. | Bronze GE : RQ-002 301/91 875 ; RQ-003 5 995/49 978 ; RQ-005 1 478/97 037 ; RQ-009 200/100 000. Après normalisation complémentaire des pays, RQ-005 porte sur 1 493/98 037. Preuves : `../reports/S2_execution.json`, `../reports/S4_couverture.json`. | Data Owner | Réduire les seuils pour accepter les anomalies ou utiliser l’âge actuel. |
| D-09 | RQ-012, souscripteur absent | Garder la règle bloquante à 100 %. Écarter les contrats de Gold avec traçabilité, et demander leur rattachement à un client réel. | 1 000 contrats source sur 100 000 ont un souscripteur absent. Preuve : `../notebooks/S3_g02.ipynb`. | Data Owner | Créer des clients fictifs. |
| D-10 | RQ-011, type de contrat inconnu | Écarter de Gold les types hors référentiel. Faire instruire T13 par le métier ; ne pas déduire un produit. | 200 contrats source : 50 pour chacun des codes T99, A01, T13 et TXX. Preuve : `../notebooks/S3_g02.ipynb`. | Data Owner ; instruction par le Steward | Ajouter un type « Autre » qui fausserait les indicateurs métier. |
| D-11 | RQ-007, pays | Normaliser les correspondances connues puis contrôler Silver. Isoler les valeurs inconnues à la porte S. | Diagnostic Bronze : 3 050 hors référentiel, dont 2 620 interprétables par correspondance et 430 inconnus. Preuves : `../notebooks/S3_g02.ipynb`, `../notebooks/S1_US07_motifs_regex.ipynb`. | Data Owner | Rejeter tous les libellés récupérables ou deviner les pays inconnus. |
| D-12 | RQ-017, garantie et renouvellement | Accepter la couverture par le contrat référencé ou un autre contrat du même souscripteur et du même type. Maintenir le contrôle bloquant en Gold. | Sur 1 200 sinistres hors période du contrat référencé, 98 sont couverts selon ce critère dans l’analyse Owner ; les 1 102 autres restent à confirmer par mesure. Preuve : `../notebooks/S3_g02.ipynb`. | Data Owner | Accepter n’importe quel contrat du client, même d’un autre type. |
| D-13 | RQ-009, type de personne | Normaliser casse, accents et abréviations. Recalculer les libellés `client` à partir des contrats, sinon isoler les cas. | 200 non-conformités Bronze GE ; 60 après normalisation des 140 libellés récupérables. Preuve : `../reports/S4_couverture.json`. | Data Owner | Transformer automatiquement tout libellé `client` en souscripteur. |

## 2. Fusion, survie et périmètre — S4, 08/11/2026

Data Owner : Ruth. Le Steward Iliana instruit les dossiers. Les propositions P-S4-06 à P-S4-12 aboutissent aux décisions D-14 à D-20.

| N° | Règle ou objet | Décision | Justification chiffrée et preuve | Rôle décideur | Alternative écartée |
|---|---|---|---|---|---|
| D-14 | RQ-019, fusion protégée | Fusion automatique si score ≥ 90 sous garde-fous ; revue de 75 inclus à moins de 90 ; maintien séparé sous 75. Nature identique, naissance identique pour PP, pas de contradiction géographique ni de fusion transitive. | Sur 200 paires : 95 vrais positifs, 0 faux positif, 5 faux négatifs ; précision 100 %, rappel 95 %. 432 paires en revue. Preuves : `../reports/S4_correctifs_synthese.json`, `../reports/S4_VALIDATION_DATA_OWNER.json`. | Data Owner, sur proposition du Steward | Généraliser la précision de l’échantillon à toutes les identités. |
| D-15 | Survie des valeurs | Garder les contacts valides ; sinon NULL et revue. Choisir le nom par fréquence puis complétude et conserver un bloc postal cohérent. Priorité CRM provisoire dans certains cas d’égalité. | 2 657 conflits recensés sur 2 231 CLI dans l’analyse de survie. Sans horodatage fiable, la fraîcheur reste à confirmer. Preuve : `../reports/S4_datasteward_synthese.json`. | Data Owner, sur proposition du Steward | Priorité générale au CRM ou à une valeur supposée plus récente. |
| D-16 | RQ-014, rapprochement BAN | Seuil 90 avec concordance du numéro, du CP et de la commune ; aucun choix automatique en cas d’égalité. Isoler les non rapprochés. | 3 958 adresses corrigées et 7 997 non rapprochées sur 100 000 ; cible de 2 % non atteinte. Preuve : `../reports/S4_correctifs_synthese.json`. | Data Owner | Inventer une adresse ou choisir un candidat sans preuve suffisante. |
| D-17 | RQ-016, statut historique | Conserver A_REVOIR pour les anciens souscripteurs sans contrat certifié ; compter l’échec de la règle. | 1 552 identités à revoir dans la configuration S4 examinée ; 1 569 dans le périmètre final S5. Preuves : `../reports/S4_couverture.json`, `../reports/S5_mesures_gold.json`. | Data Owner | Reclasser en prospect pour améliorer le taux. |
| D-18 | Acceptation de la configuration S4 | Refuser la configuration `eed9d4937fbdd7ef476637ed8bde0f722421a5d7a18804f0a5d04b972e28ba61` et sa publication. | RQ-019 échoue sur quatre populations Gold. RQ-016 reste un avertissement à 96,80 %. Preuve : `../reports/S4_VALIDATION_DATA_OWNER.json`. | Data Owner | Accepter la configuration sur la seule base des tests techniques réussis. |
| D-19 | Résidus RQ-019 | Demander une revue des identités signalées ; ne pas fusionner pour améliorer le score. | Quatre populations de signatures signalées par RQ-019, avec recouvrements possibles. Preuve : `../reports/S4_revue_identites_residuelles.json`. | Data Owner ; revue par le Steward | Assimiler informations partagées et preuve d’identité. |
| D-20 | Résultats Soda | Distinguer code natif de l’outil et décision métier de la porte ; un avertissement reste non bloquant. | Codes natifs : PASS 0, WARN 1, FAIL 2, ERROR 3. L’exécuteur applique la politique de porte. Preuves : `../reports/S4_outils.json`, `../soda/run_scan.py`. | Data Owner | Confondre un code d’outil avec une décision de publication. |

## 3. Certificat et publication — S5, 12/11/2026

Data Owner : Ruth. Le Steward Firdaouss suit les réserves ; Iliana réalise les contrôles et la publication. Le refus D-18 reste attaché à sa configuration ; D-21 approuve un autre contenu.

| N° | Objet | Décision | Justification chiffrée et preuve | Rôle décideur | Alternative écartée |
|---|---|---|---|---|---|
| D-21 | Configuration retenue | Accepter la configuration `59628e7756fc09172c20d08a8cb00aa57defdc1f96f04b9e7aae5780b8156d33`. | RQ-019 sans échec sur les quatre populations après 23 consolidations et exclusion de 377 CLI, 337 contrats et 332 sinistres associés. Preuve : `../reports/S4_RQ019_resolution.json`. | Data Owner | Réintégrer les identités incertaines pour augmenter les volumes. |
| D-22 | Critères du certificat | Exiger la conformité de tous les contrôles bloquants et le lien entre lot, configuration, mesures et empreintes. | 59 contrôles attendus, couvrant 18 règles B/S/G. Preuve : `../reports/S5_certificat_final.json`. | Data Owner | Remplacer un échec bloquant par une approbation ou une moyenne globale. |
| D-23 | Approbation du contenu | Approuver le contenu Gold et l’historique liés à la configuration retenue. Une modification impose une validation cohérente avec le nouveau contenu. | Gold : `a62b0b820e96225b76b20fa7aa0f5b3d4b84841a1c7770801e4e7fcb3ddd1667`. Historique : `e1ea0884d3bad0948c3c5e8e0e672cd51a5e538f80eb35d3273361f6867c5361`. Preuve : `../reports/S5_VALIDATION_DATA_OWNER.json`. | Data Owner | Publier un contenu différent de celui approuvé. |
| D-24 | Réserves | Maintenir la revue des 23 consolidations, des identités exclues et des statuts incertains. Ne pas inventer de contrat pour rendre un statut conforme. | RQ-016 Gold : 1 569 cas A_REVOIR, conformité 96,75 % pour une cible de 98 %. Preuve : `../reports/S5_mesures_gold.json`. | Data Owner ; instruction par le Steward | Présenter le GO comme une confirmation de toutes les identités. |
| D-25 | Condition de publication | Autoriser le chargement uniquement avec un certificat GO valide, en tout-ou-rien. | Refus sans certificat ou avec NO_GO ; cible inchangée. Preuves : `../reports/S5_refus_nominal.json`, `../reports/S5_tests.json`. | Data Owner | Publier sans certificat ou conserver un chargement interrompu. |
| D-26 | Propositions du Steward | Accepter P-S5-01, 02 et 04. Pour P-S5-03, conserver les 377 CLI exclus jusqu’à confirmation. Valider les conventions du catalogue. | RQ-025 reste hors des 59 contrôles préalables et intervient après copie, puis après commit. Preuves : `../catalogue/gold_client_unique.md`, `../reports/S5_VALIDATION_DATA_OWNER.json`. | Data Owner, sur proposition du Steward | Confondre 23 consolidations publiées sous réserve et 377 CLI exclus. |
| D-27 | Publication finale | Autoriser la publication du lot dans `crm_cible` sur le seul périmètre certifié. | Certificat `S5-d7c760617b538e9240c8541a4f7` GO : 59 contrôles conformes. RQ-025 : zéro écart et empreintes identiques pour 120 673 clients, 95 822 contrats et 88 824 sinistres. Preuves : `../reports/S5_publication_reelle.json`, `../reports/S5_preuves_finales.json`. | Data Owner | Ajouter automatiquement les lignes en quarantaine. |

## 4. Suivi des réserves

| Action | Responsable | Échéance du dossier |
|---|---|---|
| Confirmer les 23 consolidations publiées sous réserve | Firdaouss, Data Steward | 20/12/2026 |
| Instruire les 377 CLI exclus et réunir les preuves d’identité | Firdaouss, Data Steward ; arbitrage Ruth, Data Owner | 20/12/2026 |
| Garder les exclusions lors des contrôles et vérifier tout nouveau contenu avant publication | Iliana, ingénieure qualité | Avant toute réintégration ou extension |

Ces actions sont reprises du [dossier de décision](DOSSIER_GO_NOGO.md). Leur présence dans le journal ne signifie pas qu’elles ont été réalisées. Les téléphones absents et les statuts A_REVOIR restent également à traiter avec le métier.

## 5. Instruction des réserves RQ-019 : 19/12/2026

Le Data Steward Firdaouss a instruit les 377 CLI exclus et les 23 consolidations. Les recommandations initiales figurent dans [l’instruction S6](S6_data_steward_instruction.md). Les décisions datées de Ruth pour les 188 dossiers des 377 CLI figurent dans le [registre d’arbitrage](preuves/S6_dossier_identites_Ruth.csv). Chaque ligne conserve la recommandation initiale, les sources et le motif de la décision.

| Décision du 19/12/2026 | Proposition | Arbitrage de Ruth, Data Owner |
|---|---|---|
| D-28 | P-S6-01, fusion | Accepter les 109 fusions (218 CLI avant fusion). Conserver le lien aux sources et appliquer D-15 pour les valeurs survivantes. |
| D-29 | P-S6-02, séparation | Accepter 20 séparations (40 CLI). Enregistrer les seules paires inter-CLI approuvées pour ce lot et ces signatures. Refuser la réintégration de Q-012 et Q-033 (5 CLI). |
| D-30 | P-S6-03, preuves insuffisantes | Refuser la réintégration des 57 dossiers signalés (114 CLI). Avec les deux refus D-29, garder les 59 dossiers (119 CLI) et leurs dépendances en quarantaine. Firdaouss demande la pièce indiquée par dossier, puis Ruth statue à nouveau sur preuve. |
| D-31 | Périmètre du prochain contrôle | GO métier pour préparer un candidat avec les 129 dossiers acceptés (258 CLI avant fusion). La publication de ce nouveau contenu requiert les contrôles et le certificat prévus par D-22, D-23 et D-25. |

**Deux séparations restent indécidables.** Pour Q-012, les deux fiches de personne morale concordent sur l’identité normalisée, le CP et l’adresse. Le pays et le courriel divergent. Ruth demande un identifiant légal vérifié par fiche. Pour Q-033, le conflit global entre trois CLI masque une paire concordante sur l’identité, la naissance, le CP et l’adresse (`cif:K739038` et `crm:A-24283`). Les trois CLI restent ensemble en quarantaine jusqu’à vérification de cette paire. [Faits S4 par source et CLI](../reports/S4_steward_faits_identites_10861a0866494923409436de8abd36f8b743e174e172b996bd44356d7aace96a.json)

La proposition P-S6-04 concerne 23 consolidations déjà publiées. Leur revue Owner reste ouverte, dont 8 à réexaminer selon le Steward. Elles sont comptées séparément des 377 exclusions.

### Consigne à Iliana pour le prochain contrôle

1. Construire le candidat à partir des lignes `exclus_377` marquées `ACCEPTE` pour ce lot. Vérifier la répartition des 377 CLI entre 258 admissibles et 119 exclus, sans recouvrement. Vérifier zéro source issue des 119 CLI dans le candidat, y compris via un CLI survivant, et zéro contrat ou sinistre dépendant de ces exclusions. Ventiler les 337 contrats et 332 sinistres initialement exclus d’après leurs rattachements réels et conserver les autres motifs de rejet.
2. Remesurer RQ-019 sur les quatre populations Gold. Tracer les paires distinctes approuvées par D-29 et bloquer toute collision résiduelle inexpliquée. Remesurer RQ-023 (traçabilité des lignes aux sources Bronze) et RQ-024 (conservation Bronze = Silver + rejets). Enregistrer par règle et population les volumes testés, échecs et taux avec le lot, la configuration et les empreintes du candidat.
3. Vérifier tous les contrôles bloquants à 100 % et soumettre le nouveau contenu à l’approbation Owner pour son propre certificat. À la publication, vérifier RQ-025 entre Gold et CRM après copie dans la transaction, puis après commit. Le certificat S5 couvre le contenu publié le 12/11/2026.

## 6. Décision D-32 du 19/12/2026 sur le candidat S6

**Le Data Owner approuve pour certification le contenu Gold S6 du lot `L-2026-10-01`** comprenant 120 822 clients, 96 054 contrats et 89 054 sinistres. Les 59 contrôles bloquants atteignent 100 %. Chacune des 20 collisions de personnes physiques correspond à la paire et à la signature approuvées en D-29. La [validation D-32](../reports/S6_VALIDATION_DATA_OWNER.json) lie la décision aux empreintes de la configuration, de Gold, des rattachements source, de l’historique, du registre et du [rapport de contrôle](../reports/S6_controle_candidat.json).

Les 59 dossiers refusés restent en quarantaine avec leurs 119 CLI, 128 identifiants source, 105 contrats et 102 sinistres. Firdaouss poursuit la collecte des pièces avant tout nouvel arbitrage. La revue des 23 consolidations S5 reste ouverte, dont 8 à réexaminer. Les avertissements RQ-003 et RQ-016 restent à suivre.

Iliana peut engager la certification de ce contenu. Un certificat S6 GO est requis avant de charger le CRM en une transaction. Iliana vérifiera RQ-025 après copie avant le commit, puis après le commit. Tout changement du contenu ou des mesures exige une nouvelle validation.

**Exécution de D-32 le 19/12/2026.** Iliana a obtenu le [certificat GO S6](../reports/S6_certificat_final.json) et publié le périmètre approuvé dans `crm_cible`. Les trois rapprochements RQ-025 avant et après commit sont conformes. Les réserves D-30 restent ouvertes. [Preuve SQL et empreintes de publication](../reports/S6_publication_reelle.json)
