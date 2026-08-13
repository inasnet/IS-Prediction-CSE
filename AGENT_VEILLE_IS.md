# Agent supervisé de veille de l'IS

L'agent transforme les bulletins mensuels TGR en candidats auditables. Il ne
valide jamais automatiquement une nouvelle valeur fiscale.

## Utilisation

Analyser un PDF local :

```powershell
python .\58_agent_veille_is_tgr.py analyze "C:\chemin\bulletin_juin_2026.pdf"
```

Après contrôle du classeur créé dans `data/agent_is/pending`, valider la bonne
ligne (numérotation à partir de zéro) :

```powershell
python .\58_agent_veille_is_tgr.py approve "data\agent_is\pending\candidats_x.xlsx" --row 0
```

Consulter l'état :

```powershell
python .\58_agent_veille_is_tgr.py status
```

## Contrôles humains obligatoires

- bulletin officiel de la TGR ;
- période et caractère cumulé du montant ;
- colonne de réalisation, et non prévision de la Loi de finances ;
- unité MDH ;
- page et contexte archivés.

L'étape suivante du développement reliera le registre validé au recalcul du
nowcast et à la génération automatique d'un rapport mensuel.
