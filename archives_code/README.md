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
