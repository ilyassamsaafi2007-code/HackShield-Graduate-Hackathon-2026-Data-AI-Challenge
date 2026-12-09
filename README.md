# INTELLEDATA — VeriClaim AI

**VeriClaim AI** est un prototype d'aide au triage des sinistres automobiles. Il transforme un formulaire et des pièces jointes en dossier de preuves structuré, récupère les clauses contractuelles pertinentes, calcule des indicateurs de risque explicables et oriente les dossiers vers une décision indicative ou une revue humaine.

> **Avertissement :** prototype de hackathon sur données synthétiques. Il ne prend aucune décision d'assurance réelle. Le score de fraude est un score heuristique de revue, pas une probabilité statistique et jamais une preuve de fraude.

## Fonctionnalités

- Validation du formulaire JSON et des dates/montants.
- Ingestion de photos SVG, PNG, JPG, JPEG et WebP ; vérification d'intégrité, dimensions et indicateurs simples de qualité.
- Extraction de texte depuis TXT et PDF (PyMuPDF), avec extraction du montant et de la date du devis.
- EvidenceStore structuré conformément à `contracts/evidence-store.schema.json`.
- Retrieval contractuel lexical top-k avec identifiants de clauses, termes correspondants, scores de pertinence et citations conservées dans EvidenceStore.
- Score heuristique de fraude explicable en mode fallback ; pipeline optionnel Random Forest entraînable sur un CSV labellisé et autorisé. Aucun modèle entraîné n’est livré par défaut.
- Arbitre aveugle déterministe : reçoit uniquement l’EvidenceStore et le résumé de police, jamais les pièces brutes.
- Décisions indicatives : `covered`, `not_covered`, `undetermined` ; routage `automatic`, `human_review`, `fraud_review`.
- Gestion des pièces manquantes, types non supportés, chemins non sûrs et dossiers invalides.
- Interface Streamlit pour les quatre cas de démonstration et l’analyse d’un nouveau dossier, avec statut du modèle vision, du modèle fraude et des clauses récupérées.
- Intégration optionnelle YOLO pour détecter des dommages si des poids entraînés et autorisés sont installés ; fallback explicite vers revue humaine sinon.
- Scripts d’entraînement séparés pour la détection de dommages et la fraude tabulaire.
- Tests automatisés et rapport de résultats.

## Architecture

```text
JSON claim + image + TXT/PDF
           |
           v
   Validation des entrées
           |
           v
 Extracteurs déterministes
 (JSON / image integrity / PDF-TXT)
           |
           v
      EvidenceStore
           |
       +---+---+
       |       |
       v       v
 Clause RAG  Fraud rules
       |       |
       +---+---+
           |
           v
  Contrôles de cohérence
           |
           v
 Décision indicative / revue humaine
           |
           v
      JSON + Streamlit
```

L'orchestration et les règles sont déterministes. Aucun LLM ne peut ignorer une étape de contrôle. Les décisions sont fondées sur les preuves structurées et les règles explicites.

## Installation (Windows)

Python 3.10 ou plus récent est recommandé.

```bash
py -m venv .venv
.venv\Scripts\activate
py -m pip install --upgrade pip
py -m pip install -r requirements.txt
```

## Lancer l'application

```bash
py -m streamlit run app.py
```

Choisir **Dossiers de démonstration** pour afficher les quatre cas synthétiques, ou **Analyser un nouveau dossier** pour charger un formulaire JSON, une ou plusieurs images et un devis TXT/PDF.

## Format JSON minimal

```json
{
  "claim_id": "DEMO-001",
  "incident": {
    "date": "2026-11-18",
    "type": "collision",
    "description": "Choc latéral lors du stationnement"
  },
  "estimated_amount_eur": 1850,
  "attachments": []
}
```

Dans l'interface, les pièces jointes sont sélectionnées séparément. La police utilisée est choisie parmi les polices synthétiques fournies.

## Tests et évaluation

```bash
python -m pytest -q
python run_demo.py
python evaluate.py
```

Les tests couvrent les quatre cas synthétiques, les décisions attendues, les citations, la conformité EvidenceStore, les fichiers non supportés, les chemins dangereux, les entrées invalides, le retrieval contractuel, le fallback vision et le refus d'entraîner un modèle ML sur un jeu trop petit. L'évaluation est enregistrée dans `results/evaluation-metrics.json` et doit toujours être interprétée comme un résultat sur quatre cas synthétiques.

## Données

Le prototype utilise uniquement les quatre cas et pièces synthétiques fournis dans `data/`. Aucun dataset externe n'est requis pour lancer l'application. Les données VehiDE/CarDD ne sont pas intégrées au dépôt ; consultez `DATASETS.md` et les conditions de licence avant tout téléchargement ou entraînement.

## Modules ML optionnels et entraînement

### Détection visuelle des dommages

Le code `vericlaim/vision.py` peut appeler un détecteur YOLO si `models/damage_detector.pt` est présent et si `ultralytics` est installé. En l'absence de poids, l'application indique explicitement que la reconnaissance visuelle n'est pas active et ne confond pas contrôle de fichier et détection de dommage. Consultez `data/vehide/TRAINING_GUIDE.md` ; respectez les licences du dataset et n'ajoutez pas les images au dépôt.

```bash
pip install ultralytics
python scripts/train_damage_detector.py /path/to/licensed_dataset/data.yaml --epochs 50
```

### Détection de fraude tabulaire

Le pipeline `vericlaim/fraud_ml.py` entraîne un Random Forest sur des dossiers labellisés. Le fichier `fraud-training-template.csv` est uniquement un exemple de colonnes et contient trop peu de lignes : il ne faut pas l'utiliser comme preuve de performance.

```bash
python scripts/train_fraud_model.py /path/to/licensed_labelled_claims.csv
```

Les colonnes attendues, les garde-fous et les métriques sont décrits dans `data/synthetic-dataset/FRAUD_ML_TRAINING.md`. Sans modèle `models/fraud_model.joblib`, le moteur utilise le score heuristique et l'affiche comme tel.

## Limites connues et prochaines améliorations

1. **Vision** : l'intégration YOLO est prête à recevoir des poids, mais aucun poids entraîné n'est livré. Les SVG sont lus comme métadonnées uniquement ; les images raster sont contrôlées pour leur intégrité et leur qualité.
2. **Fraude** : le pipeline ML est implémenté, mais aucun modèle entraîné n'est livré car aucun dataset labellisé externe n'a été fourni. Le score par défaut reste heuristique.
3. **Contrat** : retrieval lexical explicable sur le contrat synthétique ; ce n'est pas encore un index sémantique de contrats réels ni un avis juridique.
4. **Évaluation** : quatre cas synthétiques visibles sont un test fonctionnel, pas une validation indépendante. Une évaluation séparée, plus large et documentée est nécessaire.
5. **Sécurité** : ne jamais charger de données clients réelles dans la démo publique ; ajouter authentification, journalisation sécurisée et politique de conservation avant tout déploiement.

## Équipe

- Team: **INTELLEDATA**
- Challenge: HackShield Graduate Hackathon 2026 — Data & AI
- Project: **VeriClaim AI**
- Branch attendue pour le fork : `BRANCH_INTELLEDATA`
- Membres et emails : à compléter par l'équipe avant soumission.

## Livrables

- Code source et tests dans le fork GitHub, branche `BRANCH_INTELLEDATA`.
- Rapport PDF : `INTELLEDATA_Project_Report.pdf` (compléter les noms/emails des membres).
- Guide d'installation et d'exécution : ce README.

## Experimental Kaggle fraud model

An offline Random Forest experiment is documented in `data/fraud/README.md`. It uses the Kaggle Vehicle Claim Fraud Detection CSV and is deliberately **not applied to live VeriClaim claims**: its source columns do not match the current claim schema. `vericlaim/fraud_ml.py` checks feature compatibility and abstains when required fields are missing, allowing the explainable heuristic in `engine.py` to remain active. The observed experiment metrics are recorded in `results/kaggle-fraud-metrics.json`; the low fraud-class precision (0.16) means predictions are triage signals only.

Do not commit the downloaded CSV or `models/fraud_model.joblib`. The dataset must be obtained and used under its current license and the hackathon's data rules. To reproduce the experiment after placing the CSV in `data/fraud/fraud_oracle.csv`, run `python scripts/train_kaggle_fraud_model.py`.
