# Note méthodologique — validation finale

## Architecture retenue

La prévision nationale repose d'abord sur les réalisations infra-annuelles de
la TGR, qui mesurent directement la cible à prévoir. Les données des sociétés
cotées ne sont toutefois pas abandonnées : elles constituent un bloc avancé
de variables candidates destiné à corriger le résidu du nowcast TGR.

Cette architecture hiérarchique évite d'affirmer que les sociétés cotées sont
représentatives de toutes les entreprises marocaines. Leur utilité est jugée
uniquement sur leur gain prédictif hors échantillon.

## Série longue du nowcast

Les montants des bulletins 2006-2016 sont nets, tandis que les observations
récentes 2017-2026 sont brutes. Les deux régimes sont désormais évalués
séparément. Aucune conversion arbitraire et aucun chaînage net/brut ne sont
effectués.

Avec une fenêtre de trois années antérieures :

- régime net : 7 années testées (2010-2016), MAE de 1,849 MMDH et gain de
  25,4 % face à la persistance ;
- régime brut : 6 années testées (2020-2025), MAE de 3,268 MMDH et gain de
  63,8 % face à la persistance.

Le résultat brut récent est la référence opérationnelle. Le résultat net
ancien sert de robustesse historique indépendante.

## Entreprises cotées et Transfer Learning

La comparaison annuelle confirmatoire est chronologique et porte sur cinq
années communes (2021-2025). La MAE du naïf est de 10,829 MMDH, contre
29,137 MMDH avec les indicateurs d'entreprises et 29,523 MMDH après ajout du
signal de Transfer Learning. Le Transfer Learning n'apporte donc pas de gain
confirmé au modèle annuel dans l'échantillon disponible.

Le résultat négatif est conservé et documenté. Il empêche de présenter le
Transfer Learning comme modèle final, mais constitue une expérimentation
scientifique utile sur les limites du transfert entre une cible micro et une
cible fiscale nationale.

## Challenger combiné

Une correction du nowcast TGR par les indicateurs des entreprises et le signal
de transfert a été évaluée chronologiquement. Sur les trois seules années
éligibles (2023-2025), la MAE passe de 3,164 MMDH pour le TGR seul à
1,887 MMDH pour le challenger combiné.

Ce résultat est prometteur, mais trois années ne suffisent pas pour conclure.
Le challenger reste expérimental et ne doit pas remplacer le modèle TGR avant
plusieurs nouveaux millésimes de validation ex ante.

## Qualité logicielle

La suite comprend désormais 15 tests automatisés : calcul du nowcast,
anti-fuite, intervalle, détection de l'année courante, schéma des données,
valeurs manquantes, mois invalides, doublons, montants négatifs et séparation
des régimes. Un workflow GitHub Actions exécute ces tests à chaque push et
pull request.

## Conclusion de décision

- modèle opérationnel : nowcast TGR brut ;
- robustesse historique : validation nette séparée ;
- entreprises cotées : challenger explicatif et prédictif ;
- Transfer Learning : résultat exploratoire non concluant ;
- règle de promotion : le challenger ne devient opérationnel qu'après un gain
  stable sur davantage d'années hors échantillon.
