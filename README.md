# Prévision de l'Impôt sur les Sociétés au Maroc à partir des données financières des entreprises cotées à la Bourse de Casablanca

Ce projet de stage développe une chaîne complète de traitement destinée à analyser
et à prévoir l'Impôt sur les Sociétés (IS) marocain, national et au niveau des
entreprises cotées à la Bourse de Casablanca. Il associe collecte de données
financières, contrôle de qualité, construction de panels entreprise–année,
analyse statistique et Machine Learning.

## Problématique

L'objectif central est de déterminer si le Machine Learning et la data science
permettent de prévoir l'IS marocain — au niveau national et au niveau firme —
à partir des données financières des entreprises cotées et/ou de l'historique
de l'IS national lui-même.

## État actuel du projet

Après un nombre significatif de tentatives de modélisation (transfert
d'apprentissage national et sectoriel, modèles structurels, embeddings de
texte, nouvelles variables comptables et fiscales, prix de marché externes),
le constat est cohérent et documenté par la littérature internationale
(FMI, Trésor australien, recherche académique marocaine) : **aucun modèle
testé, à quelque niveau que ce soit, ne démontre d'amélioration
statistiquement robuste par rapport à la simple persistance.**

Deux résultats se distinguent néanmoins comme validés et directement
utilisables :

- un **nowcast intra-annuel** (utiliser l'information déjà réalisée en cours
  d'année pour affiner la prévision de fin d'année) ;
- un **intervalle de prédiction calibré** autour de la persistance, comme
  quantification honnête de l'incertitude plutôt qu'une fausse précision
  ponctuelle.

Ces deux résultats sont combinés dans un outil réutilisable :
`outil_prevision_annuelle_is_depf.py` (voir
`outil_prevision_annuelle_is_depf_GUIDE.md` pour le mode d'emploi).

Les explorations et corrections méthodologiques récentes sont reproductibles
avec les scripts versionnés et leurs livrables dans `data/output/`.

## Variable cible

La variable à prédire est le montant annuel de l'Impôt sur les Sociétés,
au niveau national ou associé à chaque couple `entreprise–année` selon
l'analyse.

## Variables explicatives

Les principales variables financières mobilisées à travers le projet sont :

| Dimension | Variables |
|---|---|
| Activité | Chiffre d'affaires |
| Rentabilité | EBIT, EBITDA, résultat financier, RCAI, résultat net |
| Taille | Total de l'actif, capitaux propres |
| Structure financière | Total des dettes, dettes financières |
| Liquidité | Trésorerie et équivalents |
| Investissement | Immobilisations corporelles |
| Fiscalité | Impôt différé, taux effectif d'imposition |
| Marché externe | Prix des matières premières (World Bank), indice des prix immobiliers (Bank Al-Maghrib) |
| Contrôle | Société, année, secteur, nature des comptes |

Le RCAI désigne le **résultat courant avant impôt**. Le taux effectif
d'imposition est calculé à partir des variables fiscales et du résultat avant
impôt lorsque les données nécessaires sont disponibles.

## Démarche méthodologique

Discipline anti-p-hacking suivie tout au long du projet :

- spécification (variables, modèle, protocole de validation) figée avant
  tout résultat, jamais modifiée après coup ;
- validation à origine croissante pour les séries nationales ; certaines
  analyses exploratoires de panel utilisent une LOOCV imbriquée, dont la
  limite temporelle est explicitement documentée et fait l'objet d'une
  revalidation chronologique séparée ;
- comparaison systématique avec un modèle naïf (persistance) ;
- intervalles de confiance (bootstrap) pour juger la significativité, pas
  seulement le signe du gain ;
- un résultat négatif est rapporté aussi honnêtement qu'un résultat
  positif — plusieurs pistes explorées dans ce projet sont négatives, et
  documentées comme telles plutôt qu'écartées silencieusement.

## Organisation du projet

```text
.
├── 01_find_company_websites.py        # pipeline de collecte, fondation du projet
├── 02_download_reports.py
├── 03_extract_financials.py
├── 04_build_dataset.py
├── 05_audit_coverage.py
├── 06_clean_manifest.py
├── 07_extract_all.py
├── 77_generer_synthese_finale_stage_v3.py
├── outil_prevision_annuelle_is_depf.py   # outil réutilisable (nowcast + intervalle)
├── outil_prevision_annuelle_is_depf_GUIDE.md
├── ORGANISATION.md                        # détail des dossiers ci-dessous
├── pipeline_entreprise_v27/    # scripts 15-45 : panel entreprise, audit, validation
├── modele_national_v2/         # scripts 46-52, 62-63 : modèle national corrigé
├── transfer_learning/          # scripts 64-76 : Transfer Learning (national + sectoriel)
├── embeddings_texte/           # scripts 78, 82-85 : Transfer Learning par embeddings
├── pistes_semaine6/            # scripts 86-97, 106 : explorations complémentaires
├── archives_code/              # scripts explorés puis écartés, documentés et zippés
└── data/
    ├── input/
    └── output/
```

Voir `ORGANISATION.md` pour le détail de chaque sous-dossier, et
`archives_code/README.md` pour la liste et la justification de chaque
archive.

## Installation

Prérequis : Python 3.10 ou une version ultérieure.

```bash
python -m venv .venv
```

Sous Windows :

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Sous Linux ou macOS :

```bash
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## Exécution

Le pipeline initial de collecte s'exécute dans l'ordre suivant, depuis la
racine du projet :

```bash
python 01_find_company_websites.py
python 02_download_reports.py
python 03_extract_financials.py
python 04_build_dataset.py
python 05_audit_coverage.py
python 06_clean_manifest.py
python 07_extract_all.py
```

Les scripts des sous-dossiers (`pipeline_entreprise_v27/`,
`transfer_learning/`, etc.) s'exécutent aussi depuis la racine, par exemple :

```bash
python pistes_semaine6/91_nowcast_generalise_tous_mois_v1.py
```

Pour la prévision annuelle courante (usage régulier, pas de développement
requis) :

```bash
python outil_prevision_annuelle_is_depf.py
```

Contrôles complémentaires, sans écraser les résultats historiques :

```bash
python pistes_semaine6/107_validation_chronologique_algorithmes_panel_v1.py
python pistes_semaine6/108_diagnostic_renforce_nowcast_v1.py
python -m unittest discover -s tests -v
```

Pour reproduire exactement l'environnement audité, utiliser
`requirements-lock.txt`. Le fichier `requirements.txt` reste la liste minimale
non figée des dépendances.

## Principes de qualité

- traçabilité de la source et de l'année de chaque observation ;
- conservation de la nature sociale ou consolidée des comptes ;
- harmonisation des noms d'entreprises et des unités monétaires ;
- contrôle des doublons et des valeurs aberrantes ;
- mesure explicite du taux de couverture de chaque variable ;
- prévention des fuites de données pendant la validation ;
- comparaison systématique avec un modèle naïf ;
- reproductibilité des transformations et des résultats.

## Technologies utilisées

- Python
- pandas et NumPy
- scikit-learn
- statsmodels
- openpyxl

## Autrice

**Inas Ait Benaddi**

Projet réalisé dans le cadre d'un stage consacré à la modélisation et à la
prévision de l'Impôt sur les Sociétés, pour le compte du DEPF.
