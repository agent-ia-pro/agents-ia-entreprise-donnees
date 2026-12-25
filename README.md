---
license: cc-by-4.0
language:
- fr
pretty_name: "Agents IA en entreprise : cas d'usage, sources et adoption en France (Agent IA Pro)"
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
- config_name: adoption_secteur_taille
  data_files: data/adoption-ia/adoption-ia-entreprises-secteur-taille-2026.csv
  sep: ";"
  decimal: ","
---

# Agents IA en entreprise : cas d'usage, sources et adoption

Trois jeux de tables en français, tenus par la rédaction d'[Agent IA Pro](https://agent-ia.pro), le magazine de l'IA agentique en entreprise.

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

## 3. `adoption-ia` : qui utilise l'IA en France en 2026, par secteur et par taille

Six fichiers calculés pour l'outil [Où en est votre entreprise face à l'IA ?](https://agent-ia.pro/adoption-ia-entreprises). Séparateur point-virgule, virgule décimale, encodage UTF-8.

| Fichier | Lignes | Contenu |
| --- | --- | --- |
| `secteur-taille` | 42 | 14 secteurs croisés avec 3 tailles : taux **estimé** pour 2026, fourchette, deux et trois technologies, taux 2025 |
| `secteurs` | 32 | France et Union européenne : cinq enquêtes de 2021 à 2026, huit technologies, avance ou retard en mois |
| `tpe-pme` | 59 | baromètre France Num recalculé par secteur et taille : taux, marges, gratuit ou payant, six usages |
| `regions` | 12 | baromètre France Num : 2024, 2025, 2026, avec marges |
| `europe` | 112 | 27 pays et la moyenne, quatre tailles, date de passage au niveau français de 2026 |
| `freins` | 64 | huit raisons citées par les entreprises qui ont envisagé l'IA sans se lancer, France et Union européenne, par taille |

**Ce qui est estimé.** Eurostat publie les taux par secteur et les taux par taille, jamais les deux ensemble pour 2026. Le croisement est une estimation, ajustée sur ces deux séries de totaux (ajustement proportionnel itératif sur l'échelle logistique), à partir de la forme observée aux Pays-Bas, seul pays à publier le tableau complet. Vérifié sur 122 cases néerlandaises (écart moyen : 2,2 points) et sur 14 cases françaises de 2025 publiées par l'Insee (3,4 points ; 12 points au pire). La fourchette de chaque case est réglée sur le test français, le plus dur : elle contient 13 des 14 vrais chiffres français et 116 des 122 néerlandais. [Méthode et limites](https://agent-ia.pro/adoption-ia-entreprises/methode).

**Deux enquêtes, deux mesures.** L'enquête européenne demande aux entreprises de 10 salariés et plus laquelle de huit technologies elles emploient. Le baromètre France Num demande à celles de 0 à 249 salariés si elles utilisent des outils d'IA, et les laisse juger. Leurs taux ne se comparent pas directement. Pour le baromètre, les réponses individuelles de 2026 ne sont pas publiées : les bornes et la colonne `effectif_efficace_estime` viennent de la répartition des réponses de 2025, ramenée aux 9 655 entreprises de 2026.

Sources : Eurostat (`isoc_e_aits`, `isoc_e_aitn`, `isoc_e_airnus`, `isoc_e_airnun`, `isoc_e_aias`, `sbs_sc_ovwn21`), CBS (Pays-Bas), Insee, baromètre France Num (DGE et Crédoc, Licence Ouverte 2.0). Les scripts de calcul et de vérification sont dans `scripts/adoption-ia/` ; ils lisent les fichiers bruts de ces organismes, à placer dans un dossier `brut/` voisin.

## Licence et citation

[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.fr). Réutilisation libre, y compris commerciale, à condition de citer :

> Agent IA Pro, « Agents IA en entreprise : cas d'usage et sources publiques », https://agent-ia.pro, 2026.

Pour les fichiers `adoption-ia` :

> Agent IA Pro, « Où en est votre entreprise face à l'IA ? », d'après Eurostat, l'Insee et France Num, https://agent-ia.pro/adoption-ia-entreprises, 2026.

Aucune donnée personnelle. Les sources citées restent la propriété de leurs éditeurs : seules leurs références sont reprises.

## Mise à jour

Reconstruit depuis le magazine par `scripts/construire.mjs`. Version du 25 décembre 2026. Les fichiers `adoption-ia` sont refaits après chaque nouvelle enquête.

Contact : redaction@agent-ia.pro
