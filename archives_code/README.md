# Archive des scripts Python

Le dossier principal conserve uniquement les sept programmes décrits dans le
rapport hebdomadaire 3 :

1. `01_find_company_websites.py`
2. `02_download_reports.py`
3. `03_extract_financials.py`
4. `04_build_dataset.py`
5. `05_audit_coverage.py`
6. `06_clean_manifest.py`
7. `07_extract_all.py`

Le fichier `scripts_apres_rapport_3.zip` contient les 114 scripts intermédiaires
créés après ce rapport : validation, nettoyage, statistiques, modélisation,
prévisions et intégrations historiques.

Cette archive permet de restaurer intégralement le code détaillé si une étape
doit être reproduite ou auditée. Elle ne contient pas les données ni les
rapports PDF, qui restent à leur emplacement actuel.

## Archives ajoutées après le rapport hebdomadaire 6 (nettoyage post-correction)

Trois archives supplémentaires, créées après la correction méthodologique du
modèle national (résultat à 43\,% retiré) et la clôture du volet Transfer
Learning par embeddings de texte, pour désencombrer la racine du projet sans
perdre la traçabilité :

- **`scripts_national_retire_et_branche_macro.zip`** (12 scripts) : la
  lignée complète du modèle national retiré après audit indépendant
  (`46_v1` à `52_v1`, comparaison à ~17 spécifications sur le même
  échantillon de test) ainsi que la branche macroéconomique (`53`-`57`),
  explorée en parallèle puis abandonnée une fois la cible non sourcée et le
  biais de sélection identifiés. Remplacés par les scripts `46_v2` à
  `52_v2` toujours actifs à la racine.
- **`scripts_versions_v1_remplacees_par_v2.zip`** (3 scripts) : premières
  versions de la consolidation de la série historique longue (`69_v1`), de
  sa revalidation par le nowcast (`70_v1`) et de la synthèse finale
  (`77_v1`), chacune remplacée par une version `v2` qui intègre une source
  supplémentaire (bulletins TGR primaires) ou un périmètre de résultats
  plus large.
- **`scripts_piste_texte_sentiment_rejetee.zip`** (3 scripts) : première
  variante du Transfer Learning par embeddings de texte (score de
  similarité à des phrases-prototypes positives/négatives), explicitement
  écartée au profit d'une approche PCA + Ridge en walk-forward (`82`-`85`),
  jugée plus rigoureuse.
- **`script_piste9_prediction_direction_rejetee.zip`** (1 script) :
  `94_prediction_direction_is_v1.py`, la piste "prédire la direction
  hausse/baisse plutôt que l'ampleur" -- retirée du rapport hebdomadaire 6
  après relecture (gain non significatif, redondante avec les pistes 1 à 8
  qui posaient déjà la même question -- ces variables portent-elles un
  signal ? -- sous forme de régression).
- **`scripts_panel_national_enrichi_non_robuste_v1.zip`** (2 fichiers,
  consolidant 9 scripts d'origine : 98 à 105) : une branche exploratoire
  combinant l'historique IS national et les nouvelles données financières
  (Bloomberg Agroalimentaire/Mines) en un panel national enrichi, avec un
  protocole confirmatoire pré-enregistré (voir
  `PROTOCOLE_CONFIRMATOIRE_PANEL_ENRICHI_V1.md`, conservé à la racine).
  Résultat principal séduisant en apparence (+39,7 % vs naïf sur 5 ans),
  mais qui ne résiste pas à ses propres vérifications de robustesse
  pré-engagées : seulement +10,2 % sur un historique étendu à 14 ans (le
  modèle ne gagne que 4 années sur 14), et le gain disparaît complètement
  (-3,1 %) avec un jeu de variables alternatif tout aussi défendable
  (résultat net, capitaux propres, immobilisations au lieu de résultat
  avant impôt). Sa prévision IS 2026 (97,5 MMDH) contredit en outre le
  nowcast déjà validé sur donnée réelle de juin 2026 (118,7 MMDH). Non
  retenue dans le rapport hebdomadaire 6 -- protocole méthodologiquement
  propre, mais résultat non robuste. `panel_national_enrichi_consolide_non_retenu.py`
  reproduit l'ensemble de la chaîne (construction du panel, cibles,
  évaluation, robustesse, prévision) ; `105_comparer_algorithmes_ml_panel_enrichi_v1.py`
  est le test de comparaison d'algorithmes (Ridge/Lasso/ElasticNet/Random
  Forest/Gradient Boosting/MLP) bâti sur ce même panel -- aucun n'a battu
  la persistance, avec un gradient net où les algorithmes les plus
  flexibles (Random Forest, MLP) se sont dégradés le plus fortement.

## Nettoyage complémentaire (tri systématique des 103 scripts de la racine)

Un audit complet a tracé, pour chaque script numéroté, s'il alimente encore
une donnée ou un résultat cité dans le rapport hebdomadaire 6 (vérifié par
les chemins de fichiers réellement lus/écrits, pas seulement par
inspection). Conclusion : la grande majorité (01-07, 15-89, 90-97) forme une
chaîne de dépendances toujours active -- pas du code mort -- et reste à la
racine, désormais rangée par thème dans des sous-dossiers (voir
`ORGANISATION.md` à la racine). Seuls trois groupes se sont révélés
réellement obsolètes :

- **`scripts_regroupement_wrapper_redondant.zip`** (9 fichiers : scripts
  08-14, `REGROUPEMENT_SCRIPTS.json`, `build_regrouped_scripts.py`) :
  des scripts "wrapper" générés automatiquement qui ré-embarquent en dur,
  sous forme de dict Python, le code source d'anciens scripts déjà
  préservés tel quel dans `scripts_apres_rapport_3.zip` -- une redondance
  pure, non référencée par aucun script vivant. Le générateur lui-même
  indiquait "peut être supprimé après contrôle".
- **`scripts_protocole_ex_ante_et_veille_abandonnes.zip`** (5 fichiers :
  scripts 58-61, `AGENT_VEILLE_IS.md`) : une exploration de la semaine 5
  pour automatiser la veille/le nowcasting mensuel, abandonnée au profit de
  la mise à jour manuelle simple documentée dans
  `outil_prevision_annuelle_is_depf_GUIDE.md`.
- **`scripts_synthese_v2_remplacee_par_v3.zip`** (1 fichier :
  `77_generer_synthese_finale_stage_v2.py`) : remplacé par la version v3,
  seule citée dans le rapport (`synthese_finale_stage_v3.xlsx`).
