# Organisation du dépôt

## À la racine

- `01` à `07` : pipeline de collecte de base (sites web, rapports, extraction,
  construction du panel entreprise) -- la fondation de tout le reste.
- `77_generer_synthese_finale_stage_v3.py` : génère la synthèse consolidée de
  tous les chantiers testés.
- `outil_prevision_annuelle_is_depf.py` : l'outil réutilisable de prévision
  annuelle (nowcast + intervalle de confiance) -- voir
  `outil_prevision_annuelle_is_depf_GUIDE.md`.
- `RAPPORT_HEBDOMADAIRE_6.tex` : le rapport actif.
- `PROTOCOLE_CONFIRMATOIRE_PANEL_ENRICHI_V1.md` : protocole d'une branche
  explorée puis non retenue (voir `archives_code/README.md`).

## Sous-dossiers (scripts toujours actifs, rangés par thème)

- `pipeline_entreprise_v27/` (scripts 15-45) : audit, statistiques,
  modélisation et validation du panel entreprise -- alimente directement le
  tableau "Résultat consolidé" du rapport.
- `modele_national_v2/` (scripts 46-52, 62-63) : modèle national IS corrigé
  après audit, et préparation des flux mensuels TGR.
- `transfer_learning/` (scripts 64-76) : toutes les variantes de Transfer
  Learning testées (national, sectoriel Distributeurs, robustesse) -- y
  compris les deux versions (v1/v2) explicitement rapportées côte à côte
  pour le résultat nommé "signal source enrichi".
- `embeddings_texte/` (scripts 78, 82-85) : pipeline Transfer Learning par
  embeddings de texte (piste 1 du rapport).
- `pistes_semaine6/` (scripts 86-97, 106) : les explorations complémentaires
  de la semaine 6 -- lags firme, tuning nested CV, SARIMAX, régime fiscal,
  TL sectoriel Mines, intervalle de confiance, nowcast généralisé, fine-
  tuning par a priori, extraction et modélisation Agroalimentaire, prix des
  matières premières.

**Important : tous ces scripts se lancent depuis la racine du projet**
(`python pipeline_entreprise_v27/24_auditer_echantillon_structurel_v27.py`),
pas depuis l'intérieur du sous-dossier -- ils résolvent leurs chemins de
données (`data/...`) relativement à la racine du dépôt.

## `archives_code/`

Scripts explorés puis explicitement écartés (résultat non robuste, version
remplacée, doublon, protocole abandonné) -- voir `archives_code/README.md`
pour le détail de chaque archive et la raison de son retrait.
