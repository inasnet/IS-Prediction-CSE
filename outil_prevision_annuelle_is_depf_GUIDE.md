# Guide d'utilisation -- Outil de prévision annuelle de l'IS (DEPF)

## À quoi sert cet outil

Il donne, à tout moment de l'année, une estimation de l'IS national de fin
d'année avec deux informations complémentaires :

- **Le nowcast** : une estimation basée sur ce qui est déjà réellement
  encaissé depuis janvier (dès qu'un mois est publié par la TGR). Plus
  l'année avance, plus il est précis (jusqu'à 89 % de réduction d'erreur par
  rapport à la simple reconduction de l'année précédente, au mois d'octobre).
- **L'intervalle de prédiction** : une fourchette réaliste autour de la
  reconduction de l'année précédente, construite à partir de l'historique
  des variations annuelles de l'IS. Utile dès le 1er janvier, même sans
  aucune donnée de l'année en cours.

Les deux méthodes ont été évaluées par backtest à origine croissante
(rapports hebdomadaires 6 et 7). Le nowcast mensuel est actuellement évalué
sur un petit nombre d'années récentes ; ses métriques doivent donc être lues
avec leur nombre d'années de test. Cet outil ne fait que les
réexécuter avec la donnée la plus récente, chaque année, sans qu'il soit
nécessaire de relire ou modifier le code.

## Mise à jour annuelle (aucune compétence en programmation requise)

1. Ouvrir `data/output/is_semestriel_consolide_2006_2025_v2.xlsx`, onglet
   **"Serie consolidee"**.
2. Pour chaque nouveau mois publié dans le bulletin mensuel de la TGR,
   ajouter une ligne avec au minimum :
   - `annee` : l'année concernée
   - `mois` : le numéro du mois (1 à 12)
   - `is_cumule_mdh` : le cumul brut de l'IS encaissé depuis janvier de
     cette année-là, en MDH (colonne "Réalisations" du bulletin TGR)
3. Ne jamais modifier ou supprimer une ligne existante -- ajouter
   uniquement.
4. Enregistrer le fichier.

## Lancer l'outil

Depuis le dossier du projet :

```
python outil_prevision_annuelle_is_depf.py
```

## Lire le résultat

Ouvrir `data/output/prevision_annuelle_is_depf.xlsx` :

- **"Résumé exécutif"** : à lire en premier. Contient la prévision de
  l'année en cours (nowcast + intervalle) et les indicateurs de fiabilité.
- **"Validation nowcast"** : le détail du backtest historique, mois par
  mois -- pour vérifier la fiabilité de la méthode avant de faire
  confiance au chiffre du mois en cours.
- **"Validation intervalle"** : le détail du backtest historique de
  l'intervalle, année par année.

## Contrôles complémentaires

Le diagnostic renforcé compare des fenêtres historiques de 3 et 5 ans et
ajoute la médiane des erreurs absolues, la RMSE, le biais, les résultats année
par année et trois figures :

```
python pistes_semaine6/108_diagnostic_renforce_nowcast_v1.py
```

Les tests de non-régression de l'outil se lancent avec :

```
python -m unittest discover -s tests -v
```

## Ce que l'outil ne fait pas

- Il ne propose pas un chiffre unique "certain" -- le message central du
  projet est que l'IS est difficile à prévoir avec précision ; l'outil est
  construit pour communiquer une fourchette honnête, pas une fausse
  certitude.
- Il ne couvre pas de questions hors de son périmètre (ex. prévision à un
  horizon de plusieurs années, ou au niveau sectoriel) -- ce sont des
  usages non validés, à ne pas extrapoler à partir de cet outil.
