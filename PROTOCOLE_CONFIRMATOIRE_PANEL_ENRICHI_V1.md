# Protocole confirmatoire — panel enrichi V1

Ce protocole est fixé avant l'exécution du modèle correspondant.

- Cible : IS national brut de décembre, sources TGR validées. Les valeurs
  historiques 2015–2016 proviennent des tableaux TGR déjà fournis et le fichier
  récent reste prioritaire en cas de chevauchement.
- Information financière : `panel_national_enrichi_v1.xlsx`.
- Population : toutes les entreprises disposant de la variable en `t-1` et `t`.
- Horizon : variables de l'année `t` vers IS national de l'année `t+1`.
- Référence : persistance, soit l'IS national observé en `t`.
- Modèle unique : Ridge, alpha fixé à 1, sans recherche d'hyperparamètres.
- Variables : croissance passée de l'IS national, croissance comparable du
  chiffre d'affaires et croissance comparable du résultat avant impôt.
- Validation : origine croissante ; aucune année future n'entre dans
  l'entraînement, le prétraitement ou les bornes de correction.
- Début de test : quatre observations antérieures au minimum.
- Métriques : MAE, RMSE, erreur absolue annuelle et nombre de victoires face à
  la persistance.
- Statut : évaluation confirmatoire interne, mais exploratoire au sens
  statistique en raison du très faible nombre d'années.

Les autres variables du panel restent disponibles pour les analyses
descriptives et de sensibilité. Elles ne seront pas ajoutées au modèle après
observation de ses résultats.

## Amendement de robustesse fondé sur la littérature et la couverture

Après intégration complète du classeur fourni par l'encadrante, la règle de
couverture est fixée à 60 %. Un seul modèle de robustesse est autorisé : IS
retardé, chiffre d'affaires, résultat net, capitaux propres et immobilisations
corporelles. Le RCAI est remplacé par le résultat net dans cette variante afin
de limiter la redondance. Ce modèle ne remplacera pas le modèle principal en
fonction de ses performances. Il est évalué à origine croissante avec au moins
huit observations d'apprentissage, sur la série historique harmonisée.
