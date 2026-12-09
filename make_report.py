import json
from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, ListFlowable, ListItem

ROOT = Path(__file__).resolve().parent
metrics = json.loads((ROOT / "results/evaluation-metrics.json").read_text(encoding="utf-8"))
results = json.loads((ROOT / "results/all-decisions.json").read_text(encoding="utf-8"))
output = ROOT / "INTELLEDATA_Project_Report.pdf"
styles = getSampleStyleSheet()
styles.add(ParagraphStyle(name="CoverTitle", parent=styles["Title"], fontSize=25, leading=30, alignment=TA_CENTER, textColor=colors.HexColor("#15324B"), spaceAfter=12))
styles.add(ParagraphStyle(name="Sub", parent=styles["Normal"], fontSize=12, leading=17, alignment=TA_CENTER, textColor=colors.HexColor("#456")))
styles.add(ParagraphStyle(name="H1x", parent=styles["Heading1"], fontSize=16, leading=20, textColor=colors.HexColor("#15324B"), spaceBefore=12, spaceAfter=7))
styles.add(ParagraphStyle(name="H2x", parent=styles["Heading2"], fontSize=11, leading=14, textColor=colors.HexColor("#205A78"), spaceBefore=8, spaceAfter=4))
styles.add(ParagraphStyle(name="Smallx", parent=styles["BodyText"], fontSize=8.5, leading=12))
styles.add(ParagraphStyle(name="Note", parent=styles["BodyText"], fontSize=9, leading=13, backColor=colors.HexColor("#EEF4F7"), borderPadding=7, spaceBefore=5, spaceAfter=8))

def P(txt, style="BodyText"):
    return Paragraph(txt, styles[style])

def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.grey)
    canvas.drawString(18*mm, 12*mm, "INTELLEDATA | VeriClaim AI | HackShield Graduate Hackathon 2026")
    canvas.drawRightString(192*mm, 12*mm, f"Page {doc.page}")
    canvas.restoreState()

story = [Spacer(1, 30*mm), P("INTELLEDATA", "CoverTitle"), P("VERICLAIM AI", "CoverTitle"),
         P("Prototype d'analyse et de triage explicable des sinistres automobiles", "Sub"), Spacer(1, 12*mm),
         P("HackShield Graduate Hackathon 2026 — Data &amp; AI Challenge", "Sub"), Spacer(1, 22*mm),
         P("Équipe : <b>INTELLEDATA</b><br/>Branche GitHub prévue : <b>BRANCH_INTELLEDATA</b><br/>Version : prototype intermédiaire", "Sub"),
         Spacer(1, 18*mm), P("Membres de l'équipe : à compléter avant soumission<br/>Noms et emails : [MEMBRE 1 — EMAIL] ; [MEMBRE 2 — EMAIL] ; [MEMBRE 3 — EMAIL]", "Sub"),
         Spacer(1, 20*mm), P("Document de projet — 9 décembre 2026", "Sub"), PageBreak()]

story += [P("1. Résumé exécutif", "H1x"), P("VeriClaim AI est un prototype d'aide au traitement initial des sinistres automobiles. Il reçoit un formulaire JSON et des pièces jointes image et document, vérifie les entrées, extrait des éléments factuels, construit un EvidenceStore, récupère des clauses d'un contrat synthétique, calcule des indicateurs de risque explicables et oriente le dossier vers une décision indicative ou une revue humaine."),
P("Le prototype vise le niveau Intermédiaire décrit dans le brief : deux modalités, EvidenceStore, retrieval contractuel avec citations, score de fraude élémentaire et revue humaine. Il ne constitue pas un système de décision d'assurance prêt pour la production.", "Note"),
P("2. Problème et objectifs", "H1x"), P("Le traitement d'un sinistre nécessite de croiser les déclarations, les justificatifs, les photos et les conditions du contrat. L'objectif est de structurer les informations disponibles et de rendre les raisons d'une orientation vérifiables, tout en conservant une étape humaine pour les dossiers incomplets ou suspects."),
P("Objectifs fonctionnels", "H2x"), P("• Valider les champs essentiels du dossier et les pièces jointes.<br/>• Analyser au moins deux modalités : formulaire/texte documentaire et image.<br/>• Stocker les éléments extraits dans un EvidenceStore conforme au JSON Schema fourni.<br/>• Récupérer les clauses contractuelles pertinentes et conserver leurs identifiants.<br/>• Calculer un score heuristique explicable et gérer l'abstention/revue humaine.<br/>• Exporter la décision structurée en JSON et afficher le parcours dans Streamlit."),
P("3. Architecture et workflow", "H1x"), P("Le coordinateur est du code déterministe. Il valide les entrées, lance les extracteurs, agrège les preuves, recherche les clauses, calcule les indicateurs et applique les règles de routage. Aucun modèle de langage ne choisit quelles étapes de contrôle peuvent être omises."),
P("Flux : formulaire JSON + image + devis TXT/PDF → validation → extracteurs spécialisés → EvidenceStore → récupération des clauses et règles de fraude → contrôle de cohérence → décision indicative / revue humaine → export JSON et interface Streamlit."),
P("Frontière EvidenceStore et arbitre aveugle", "H2x"), P("Les décisions finales sont recalculées par vericlaim/arbitrator.py à partir de l'EvidenceStore et d'un résumé de police. L'arbitre ne reçoit ni photos, ni PDF, ni pièces brutes. Il applique les règles de couverture, les contrôles de présence des preuves et les signaux de fraude déjà structurés. Les citations sont contrôlées en vérifiant que les clauses citées ont une entrée correspondante dans EvidenceStore."),
P("4. Données et sources", "H1x"), P("Le prototype utilise le pack synthétique livré avec le dépôt officiel : quatre dossiers, polices synthétiques, contrat synthétique, images SVG et devis texte. Les noms, identifiants, dates et montants sont fictifs. Aucun dataset externe ni donnée client réelle n'est requis pour exécuter la démonstration."),
P("CarDD et VehiDE sont évoqués dans la documentation du challenge comme pistes de données visuelles. Ils ne sont pas intégrés à ce dépôt. Toute utilisation future devra respecter les licences et conditions des auteurs ; les données téléchargées ne doivent pas être commitées sans autorisation."),
P("5. Modèles, algorithmes et technologies", "H1x"), P("Technologies : Python, Streamlit, PyMuPDF pour l'extraction de texte PDF, Pillow pour le contrôle de l'intégrité et de dimensions des images, JSON Schema/jsonschema pour la validation de la structure EvidenceStore, pytest pour les tests."),
P("Extraction documentaire", "H2x"), P("Le moteur extrait le texte des fichiers TXT/PDF et recherche des motifs de montant total et de date du devis. Les champs extraits sont enregistrés comme preuves avec leur source et leur confiance indicative."),
P("Traitement image et intégration Computer Vision", "H2x"), P("Les SVG sont lus comme métadonnées uniquement. Les formats raster sont contrôlés pour leur intégrité, leurs dimensions et un indicateur simple de qualité. Un adaptateur optionnel YOLO (vericlaim/vision.py) peut exécuter une détection de dommages si des poids entraînés sont présents dans models/damage_detector.pt et si ultralytics est installé. Aucun poids YOLO entraîné n'est livré ; sans poids, le système indique explicitement que la reconnaissance visuelle n'est pas active et exige une vérification humaine."),
P("Score de fraude et pipeline ML", "H2x"), P("Le fallback par défaut est un agrégat heuristique : écart relatif important entre montant déclaré et devis (poids 0,45) et devis daté avant le sinistre (poids 0,40), plafonné à 1. Un pipeline Random Forest optionnel (vericlaim/fraud_ml.py) est fourni pour entraîner un modèle sur un CSV labellisé autorisé, avec séparation train/test, rapport de classification, matrice de confusion et ROC-AUC. Un Random Forest expérimental a été entraîné séparément sur le dataset Kaggle Vehicle Claim Fraud Detection (15 420 lignes). Sur le split test utilisé, ROC-AUC = 0,823 et PR-AUC (Average Precision) = 0,204 ; la précision de la classe fraude est faible (0,16) malgré un rappel de 0,69. Ce modèle n'est pas branché aux sinistres VeriClaim : ses variables Kaggle ne correspondent pas aux champs du formulaire. Le moteur continue donc d'utiliser le score heuristique explicable jusqu'à la création et validation d'un adaptateur de variables. Le score par défaut n'est pas une probabilité et les signaux ne constituent jamais une accusation."),
P("Récupération contractuelle (RAG lexical)", "H2x"), P("Le module vericlaim/rag.py découpe le contrat en clauses, tokenise le texte et classe les clauses par recouvrement transparent des termes de la requête. Il expose les identifiants, les termes correspondants et un score de pertinence lexical (non probabiliste). Les clauses appliquées sont ensuite enregistrées dans EvidenceStore avec leurs références et le contrôle de citation."),
P("6. Décisions et cas de démonstration", "H1x")]
rows = [["Dossier", "Résultat attendu", "Routage", "Risque", "Observation"]]
notes = {
"CLM-SYN-001":"Collision couverte, pièces disponibles, franchise appliquée.",
"CLM-SYN-002":"Devis absent : abstention et revue humaine.",
"CLM-SYN-003":"Montant et chronologie incohérents : revue fraude.",
"CLM-SYN-004":"Panne mécanique exclue de la garantie collision."
}
for r in results:
    rows.append([r["claim_id"], r["decision"], r["route"], r["fraud_risk"], notes.get(r["claim_id"], "")])
t = Table(rows, colWidths=[27*mm, 29*mm, 29*mm, 19*mm, 70*mm], repeatRows=1)
t.setStyle(TableStyle([("BACKGROUND", (0,0), (-1,0), colors.HexColor("#15324B")), ("TEXTCOLOR", (0,0), (-1,0), colors.white), ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"), ("FONTSIZE", (0,0), (-1,-1), 8), ("GRID", (0,0), (-1,-1), .4, colors.HexColor("#CBD5DC")), ("VALIGN", (0,0), (-1,-1), "TOP"), ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#F3F6F8")]), ("LEFTPADDING", (0,0), (-1,-1), 5), ("RIGHTPADDING", (0,0), (-1,-1), 5), ("TOPPADDING", (0,0), (-1,-1), 5), ("BOTTOMPADDING", (0,0), (-1,-1), 5)]))
story += [t, Spacer(1, 5*mm), P("7. Protocole d'évaluation et résultats", "H1x"), P("Le script evaluate.py exécute le moteur sur les quatre cas synthétiques visibles et compare la décision, le routage et le niveau de risque aux labels expected-results.json du dépôt. Le script mesure également le temps de traitement local de cette exécution."),]
metric_rows = [["Mesure", "Résultat observé"], ["Nombre de cas", str(metrics["n_cases"])], ["Exactitude décision", f'{metrics["decision_accuracy"]:.0%}'], ["Exactitude routage", f'{metrics["route_accuracy"]:.0%}'], ["Concordance niveau risque", f'{metrics["fraud_risk_label_accuracy"]:.0%}'], ["Taux orienté revue humaine/fraude", f'{metrics["human_or_fraud_review_rate"]:.0%}'], ["Temps total mesuré", f'{metrics["total_processing_seconds"]:.6f} s'], ["Temps moyen par dossier", f'{metrics["mean_processing_seconds_per_case"]:.6f} s']]
mt = Table(metric_rows, colWidths=[90*mm, 80*mm])
mt.setStyle(TableStyle([("BACKGROUND", (0,0), (-1,0), colors.HexColor("#205A78")), ("TEXTCOLOR", (0,0), (-1,0), colors.white), ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"), ("GRID", (0,0), (-1,-1), .4, colors.HexColor("#CBD5DC")), ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#F3F6F8")]), ("FONTSIZE", (0,0), (-1,-1), 9), ("PADDING", (0,0), (-1,-1), 6)]))
story += [mt, Spacer(1, 4*mm), P("Interprétation : les résultats observés sont de 4/4 sur ce petit jeu synthétique conçu pour le développement. Ils ne démontrent pas une performance généralisable, ne constituent pas une validation indépendante et ne doivent pas être présentés comme une mesure de performance en production.", "Note"),
P("8. Tests logiciels", "H1x"), P("La suite pytest comprend 18 tests : résultats attendus sur les quatre cas, montant éligible après franchise, revue humaine pour pièces manquantes, détection des incohérences, clause d'exclusion, validation des dates, conformité EvidenceStore au schéma officiel, résolution des citations, type de fichier non supporté, chemin de fichier dangereux, police manquante, retrieval contractuel, validation de citation, fallback vision sans poids et refus d'entraîner sur un jeu trop petit. Résultat de la dernière exécution : 18 tests réussis."),
P("9. Gestion des erreurs et supervision humaine", "H1x"), P("Les dossiers invalides, pièces absentes, formats non supportés, documents illisibles, images invalides ou de faible qualité et incohérences conduisent à un état explicite et/ou à une revue humaine. Les signaux de fraude ne sont pas assimilés à une preuve. Le personnel habilité doit vérifier les pièces et les conditions contractuelles avant toute décision réelle."),
P("10. Limites, coûts et risques", "H1x"), P("Le prototype fonctionne localement et ne fait aucun appel à une API externe ; aucun coût d'inférence cloud n'est engagé. Le temps mesuré dépend de la machine et du cache local. Les temps fournis ne sont pas un benchmark matériel contrôlé."),
P("Limites majeures", "H2x"), P("• Le modèle Kaggle est expérimental et non connecté aux sinistres réels/synthétiques de VeriClaim, car les schémas de variables diffèrent.<br/>• Le score opérationnel reste heuristique et n'est pas une probabilité calibrée.<br/>• Aucun poids de vision entraîné n'est livré : l'adaptateur YOLO attend un dataset et des poids valides.<br/>• Les quatre dossiers de démonstration sont trop peu nombreux et les labels sont visibles.<br/>• Le retrieval contractuel est lexical et limité au contrat synthétique.<br/>• Pas d'authentification, portail de validation humaine, base de données ni journalisation de production."),
P("Améliorations futures", "H2x"), P("Obtenir l’autorisation/licence d’un dataset visuel (CarDD selon la procédure des auteurs ou VehiDE après vérification), entraîner puis évaluer le détecteur sur un split de test indépendant (précision, rappel, mAP50, mAP50-95), obtenir un dataset autorisé aligné sur les champs de sinistre VeriClaim, construire un adaptateur de variables validé et réévaluer le modèle fraude avec contrôle des fuites et métriques adaptées, développer un OCR plus robuste, indexer des contrats autorisés et construire un portail de revue avec audit trail."),
P("11. Reproductibilité et exécution", "H1x"), P("Installation : créer un environnement Python, installer requirements.txt, puis exécuter python -m streamlit run app.py. Tests : python -m pytest -q (18 tests réussis lors de la dernière exécution locale). Démonstration batch : python run_demo.py. Évaluation : python evaluate.py. Les scripts optionnels de formation sont scripts/train_damage_detector.py et scripts/train_fraud_model.py. Les sorties sont enregistrées dans results/."),
P("12. État de soumission", "H1x"), P("À vérifier par l'équipe avant l'envoi : compléter les noms et emails des membres ; créer le fork GitHub du dépôt officiel ; créer la branche BRANCH_INTELLEDATA ; pousser le code et ce rapport ; vérifier les règles de soumission et effectuer une démonstration complète depuis un environnement propre. Ne pas ajouter de secrets, données personnelles ou datasets dont la licence ne permet pas la redistribution."),
P("Fin du rapport — INTELLEDATA", "Sub")]

doc = SimpleDocTemplate(str(output), pagesize=A4, rightMargin=18*mm, leftMargin=18*mm, topMargin=17*mm, bottomMargin=20*mm, title="INTELLEDATA VeriClaim AI Project Report", author="INTELLEDATA")
doc.build(story, onFirstPage=footer, onLaterPages=footer)
print(output)
