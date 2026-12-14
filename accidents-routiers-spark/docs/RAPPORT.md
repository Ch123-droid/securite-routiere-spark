# Rapport — Sécurité routière au Maroc 2021-2024 : pipeline Apache Spark

**Contrôle Processus décisionnel Big Data — 5ᵉ année IA & Data, EMSI** · Groupe : `<< noms >>`
Jeu de données : data.gov.ma, thématique *Sécurité routière* — fiche : `<< lien de la fiche >>`

## 1. Problématique et intérêt décisionnel
Les accidents augmentent (+25 % entre 2021 et 2024). Cette hausse produit-elle plus de morts ? Où agir en priorité ? Que anticiper pour 2025-2026 ?

## 2. Données
4 fichiers XLSX annuels (indicateurs × agglomération / hors agglomération / total), fusionnés en **8 observations** (4 années × 2 zones, 5 indicateurs). Contrôles à la collecte : Total = Agglo + Hors agglo et Victimes = Tués + Graves + Légers → 28/28 OK.
**Limite majeure :** 8 observations ne constituent pas du Big Data par le volume. Le projet démontre une architecture Big Data et une démarche statistique adaptée aux petits échantillons.

## 3. Architecture
Fusion XLSX → flux simulé (1 fichier JSON par année × zone) → **Structured Streaming** (`foreachBatch`) → **Bronze** (brut) → validation **Spark SQL** (zone normalisée, valeurs négatives, cohérence des victimes, doublons) → **Quarantaine** (rejets + motif) / **Silver** → **Gold** (létalité, gravité, variations via `LAG`) → **MLlib** → API FastAPI (PySpark) → dashboard Next.js. Stockage Parquet en local, Delta sur Databricks.
Démonstration du contrôle qualité : 2 enregistrements corrompus injectés, tous deux rejetés (`incoherence_victimes`, `valeur_negative_ou_nulle`).

## 4. Résultats Spark SQL
- Hors agglomération : ≈ 53 % des tués pour ≈ 20 % des accidents ; létalité 4,6 à 5,0 fois supérieure (≈ 7,5 contre 1,6 tués/100 accidents en 2024).
- Létalité nationale : 3,21 (2021) → 2,81 (2024) pour 100 accidents.
- **Décomposition 2021→2024** : Δtués = +339 = effet volume +766 + effet gravité −427 (agglo : +451/−195 ; hors agglo : +315/−232).
- Alerte : blessés graves pour 100 accidents en agglomération 8,5 (2023) → 10,0 (2024).

## 5. Machine learning (MLlib)
**Validation leave-one-out** (8 ré-entraînements) ; R² d'apprentissage non utilisé comme critère.

| Modèle | RMSE | MAE | Erreur moy. |
|---|---|---|---|
| Accidents seuls | 190 | 166 | 8,9 % |
| **Accidents + zone (retenu)** | **106** | **82** | **4,3 %** |
| Accidents × zone | 120 | 92 | 4,6 % |
| Baseline (létalité moyenne de la zone) | 120 | 99 | 5,1 % |

Coefficients du modèle retenu : +100 accidents ≈ +1,2 tués (p = 0,027) ; hors agglomération ≈ +1 244 tués à volume égal (p = 0,008) ; R² ajusté 0,86 (descriptif). Le gain sur la baseline est modeste : l'essentiel du signal est « chaque zone a sa létalité ».
**KMeans** (variables standardisées) : k = 2 retenu (silhouette 0,96) ; les clusters coïncident exactement avec les zones — il confirme, il ne découvre pas.

**Projections 2025-2026 (scénarios, intervalles de prédiction à 95 %)** — tués nationaux :
stabilisation 3 997 [3 616 ; 4 378] ; tendance 4 133 [3 683 ; 4 583] (2025) et 4 280 [3 739 ; 4 822] (2026) ; accélération 4 615 [3 834 ; 5 397] (2026).

## 6. Application
Backend FastAPI avec session PySpark (Spark SQL + modèle MLlib chargé). Interface : vue d'ensemble, volume vs gravité, modèle ML, projections, **simulateur « et si… »** (interroge le modèle), suivi du pipeline en direct, explorateur Spark SQL, mode sombre.

## 7. Recommandations
1. Cibler le hors-agglomération (contrôles de vitesse, secours rapides) : meilleur rendement par accident évité.
2. Maintenir les mesures qui font baisser la létalité (−427 tués évités).
3. Surveiller la hausse des blessés graves en ville, signal précurseur possible.

## 8. Limites
8 observations (résultats descriptifs, intervalles larges) ; pas de composante temporelle dans le modèle (probable surestimation en projection) ; indépendance des erreurs entre zones approximative ; scénarios d'accidents = hypothèses, « accélération » hors plage observée ; données nationales agrégées (pas de région, mois ni cause). Piste : jeux de données par région/mois/cause.

## 9. Reproductibilité
Voir `README.md`. Databricks : code adapté (Delta, serverless) mais non exécuté sur Databricks par les auteurs de cet assistant ; à vérifier avant démo.
