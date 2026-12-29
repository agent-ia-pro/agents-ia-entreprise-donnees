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
- config_name: commande_publique_marches
  data_files: data/commande-publique-ia/commande-publique-ia-marches-verifies-2020-2026.csv
  sep: ";"
  decimal: ","
- config_name: commande_publique_evolution
  data_files: data/commande-publique-ia/commande-publique-ia-evolution-2020-2026.csv
  sep: ";"
  decimal: ","
- config_name: commande_publique_regions
  data_files: data/commande-publique-ia/commande-publique-ia-regions-2026.csv
  sep: ";"
  decimal: ","
- config_name: commande_publique_cas_usage
  data_files: data/commande-publique-ia/commande-publique-ia-cas-usage-2026.csv
  sep: ";"
  decimal: ","
---

# Agents IA en entreprise : cas d'usage, sources, adoption et commande publique

Quatre jeux de tables en français, tenus par la rédaction d'[Agent IA Pro](https://agent-ia.pro), le magazine de l'IA agentique en entreprise.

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

## 4. `commande-publique-ia` : combien le secteur public français dépense-t-il réellement en IA (2020-2026) ?

Sept fichiers calculés pour l'[Observatoire de la commande publique IA en France (2020-2026)](https://agent-ia.pro/commande-publique-ia). Séparateur point-virgule, virgule décimale, encodage UTF-8 avec BOM.

| Fichier | Lignes | Contenu |
| --- | --- | --- |
| `evolution-2020-2026` | 7 | Série annuelle 2020-2026 : Cœur IA, marchés fermes et subséquents, accords-cadres directs, centrales d'achat, agents IA, périmètre élargi et consultations BOAMP |
| `acheteurs-familles-2026` | 6 | Six familles d'acheteurs (centrales, opérateurs, État et ministères, collectivités, hôpitaux et santé, universités) : montants, parts et médianes |
| `regions-2026` | 18 | 18 régions INSEE (13 métropole + 5 DROM) : montants et marchés hors centrales et totaux, premier acheteur direct |
| `prestataires-ecosysteme-2026` | 6 | Six écosystèmes (ESN et conseil, startups et PME IA, éditeurs et MedTech, formation et recherche, hyperscalers en direct, autres) avec partage égal sur multi-attributaires |
| `cas-usage-2026` | 8 | Huit cas d'usage IA financés : montants, parts, médianes et ventilation annuelle 2020-2026 |
| `marches-verifies-2020-2026` | 545 | Registre complet des 545 marchés vérifiés (442 Cœur IA + 103 mixtes, dont 68 agents IA et IA générative), enrichis SIRENE et anonymisés RGPD pour les entrepreneurs individuels |
| `boamp-consultations-2020-2026` | 7 | Appels d'offres uniques IA, avis d'attribution et rectificatifs vérifiés au BOAMP (700 avis, 423 consultations uniques) |

**Double contrôle sémantique et purge forensique.** Sur 1 761 015 marchés des DECP consolidées (`decp.parquet`, mis à jour le 29 décembre 2026), 2 889 candidats ont été isolés puis nettoyés en deux passes sémantiques indépendantes sur intitulés complets (taux d'accord de 94,5 % sur les marchés > 1 €, 97,1 % sur les cas d'usage, 97,6 % sur le drapeau agents IA) suivies d'une déduplication forensique (D1 multi-attributaires, D2 centrales d'achat et adhésions, D3 marchés subséquents). Plus de 383 M€ de faux positifs (codes comptables `IA100`-`IA900`, sigle `VSA` dans les transports scolaires, lots hors IA sous accords-cadres chapeaux) et de doubles comptes ont été purgés. Vérification indépendante en Node.js (`scripts/commande-publique-ia/verif.mjs`) : 0 écart sur tous les totaux, ventilations et CSV. [Méthode, faux positifs et limites](https://agent-ia.pro/commande-publique-ia/methode).

**Anonymisation RGPD.** Les 6 titulaires identifiés comme entrepreneurs individuels (`nature_juridique = 1000` dans SIRENE) sont systématiquement remplacés par « Prestataire indépendant (EI) » sans aucun nom de personne physique ni SIRET.

Sources : Données Essentielles de la Commande Publique (DECP) consolidées (`decp.parquet`, DAJ / data.gouv.fr, Licence Ouverte 2.0, 29 décembre 2026), API ouverte du BOAMP v2.1 (DILA, Licence Ouverte 2.0), API Recherche d'Entreprises / base SIRENE (DINUM / Insee, Licence Ouverte 2.0). Les scripts de consolidation, d'enrichissement et de vérification sont dans `scripts/commande-publique-ia/`.

## Licence et citation

[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.fr). Réutilisation libre, y compris commerciale, à condition de citer :

> Agent IA Pro, « Agents IA en entreprise : cas d'usage et sources publiques », https://agent-ia.pro, 2026.

Pour les fichiers `adoption-ia` :

> Agent IA Pro, « Où en est votre entreprise face à l'IA ? », d'après Eurostat, l'Insee et France Num, https://agent-ia.pro/adoption-ia-entreprises, 2026.

Pour les fichiers `commande-publique-ia` :

> Agent IA Pro, « Observatoire de la commande publique IA en France (2020-2026) », d'après les DECP consolidées (DAJ / data.gouv.fr), le BOAMP (DILA) et SIRENE (Insee), https://agent-ia.pro/commande-publique-ia, décembre 2026.

Aucune donnée personnelle. Les sources citées restent la propriété de leurs éditeurs : seules leurs références sont reprises.

## Mise à jour

Reconstruit depuis le magazine par `scripts/construire.mjs`. Version du 29 décembre 2026. Les fichiers `adoption-ia` et `commande-publique-ia` sont mis à jour annuellement.

Contact : redaction@agent-ia.pro
