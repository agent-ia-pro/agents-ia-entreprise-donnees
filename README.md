---
license: cc-by-4.0
language:
- fr
pretty_name: "Agents IA en entreprise : cas d'usage et sources publiques (Agent IA Pro)"
tags:
- agents-ia
- intelligence-artificielle
- entreprise
- pme
- cas-d-usage
size_categories:
- n<1K
configs:
- config_name: cas_usage
  data_files: data/cas_usage_agents_ia.csv
- config_name: sources
  data_files: data/sources_publiques_agents_ia.csv
---

# Agents IA en entreprise : cas d'usage et sources publiques

Deux tables en français, tenues par la rédaction d'[Agent IA Pro](https://agent-ia.pro), le magazine de l'IA agentique en entreprise.

## 1. `cas_usage_agents_ia` : 20 cas d'usage d'agents IA

Le catalogue qui sert au [Diagnostic](https://agent-ia.pro/diagnostic) du magazine : pour chaque cas, ce que fait l'agent, la fonction de l'entreprise concernée (service client, finance, RH, juridique, opérations, informatique, direction), les tâches qu'il prend en charge, les outils qu'il touche, son niveau de complexité (simple, intermédiaire, complexe) et les indicateurs qui permettent d'en mesurer l'effet.

Quand le cas figure dans le livre blanc *Les audacieux de l'IA* (Bpifrance Conseil et Siparex, avril 2026), le coût de projet observé (en euros hors taxes) et la durée du projet sont repris, avec cette source dans la colonne `source_cout_duree`. Les autres cas n'ont pas de chiffre : aucun montant n'est estimé ici.

| Colonne | Contenu |
| --- | --- |
| `id` | identifiant court |
| `cas_usage`, `description` | le cas, en une ligne puis en une phrase |
| `fonction_principale`, `fonctions` | fonctions de l'entreprise concernées (séparées par `\|`) |
| `taches`, `outils_concernes` | tâches prises en charge, outils où l'agent agit |
| `complexite` | simple, intermédiaire ou complexe |
| `indicateurs_de_mesure` | ce qu'il faut mesurer pour juger le cas |
| `cout_projet_min_eur_ht`, `cout_projet_max_eur_ht`, `duree_projet`, `source_cout_duree` | quand une source publique les donne |
| `article` | l'article du magazine qui traite le cas |

## 2. `sources_publiques_agents_ia` : 304 sources

Chaque document public (étude, rapport, communiqué, page de prix, texte réglementaire, article de presse) cité par les 19 articles de fond du magazine : titre, éditeur, date de consultation ou de publication, adresse, et l'article qui le cite. Une bibliographie de départ pour qui travaille sur les agents IA en entreprise en France.

## Licence et citation

[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.fr). Réutilisation libre, y compris commerciale, à condition de citer :

> Agent IA Pro, « Agents IA en entreprise : cas d'usage et sources publiques », https://agent-ia.pro, 2026.

Aucune donnée personnelle. Les sources citées restent la propriété de leurs éditeurs : seules leurs références sont reprises.

## Mise à jour

Reconstruit depuis le magazine par `scripts/construire.mjs`. Version du 8 décembre 2026.

Contact : redaction@agent-ia.pro
