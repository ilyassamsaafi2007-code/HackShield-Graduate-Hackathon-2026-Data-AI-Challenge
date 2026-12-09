import json
import tempfile
from pathlib import Path
import streamlit as st
from vericlaim.engine import load_reference_data, analyze_claim

st.set_page_config(page_title="INTELLEDATA | VeriClaim AI", page_icon="🚗", layout="wide")
st.title("🚗 INTELLEDATA — VeriClaim AI")
st.caption("Evidence-first automobile claim triage | Explainable rules | Human-in-the-loop")
st.info("Prototype éducatif sur données synthétiques. Ce système ne prend aucune décision d'assurance réelle et le score fraude n'est ni une probabilité entraînée ni une preuve de fraude.")

claims, policies, contract = load_reference_data()
mode = st.sidebar.radio("Mode", ["Dossiers de démonstration", "Analyser un nouveau dossier"])

if mode == "Dossiers de démonstration":
    by_id = {c["claim_id"]: c for c in claims}
    selected = st.sidebar.selectbox("Choisir un dossier", list(by_id))
    claim = by_id[selected]
    result = analyze_claim(claim, policies[claim["policy_id"]], contract)
else:
    st.subheader("Soumettre un dossier")
    st.write("Ajoutez le formulaire JSON, une image du dommage et un devis TXT/PDF. Les données restent dans cette session de démonstration.")
    form_file = st.file_uploader("Formulaire de sinistre (JSON)", type=["json"])
    image_files = st.file_uploader("Photo(s) du véhicule", type=["png", "jpg", "jpeg", "webp", "svg"], accept_multiple_files=True)
    document_files = st.file_uploader("Devis ou justificatif", type=["txt", "pdf"], accept_multiple_files=True)
    selected_policy = st.selectbox("Police synthétique à utiliser", list(policies))
    if st.button("Analyser le dossier", type="primary"):
        if not form_file:
            st.error("Le formulaire JSON est obligatoire.")
            st.stop()
        try:
            claim = json.loads(form_file.getvalue().decode("utf-8"))
        except Exception as exc:
            st.error(f"JSON invalide : {exc}")
            st.stop()
        if not isinstance(claim, dict):
            st.error("Le JSON doit contenir un objet de dossier.")
            st.stop()
        claim["policy_id"] = selected_policy
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            attachments = []
            for uploaded in image_files + document_files:
                safe_name = Path(uploaded.name).name
                target = tmp_path / safe_name
                target.write_bytes(uploaded.getvalue())
                attachments.append(safe_name)
            claim["attachments"] = attachments
            result = analyze_claim(claim, policies[selected_policy], contract, base_dir=tmp_path)
        st.session_state["last_result"] = result
    else:
        result = st.session_state.get("last_result")
        if result is None:
            st.stop()

if result.get("status") == "invalid_input":
    st.error("Dossier invalide")
    st.write(result.get("errors", []))
else:
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Décision", result["decision"].replace("_", " ").upper())
    c2.metric("Risque fraude", f'{result["fraud_score"]:.0%}')
    c3.metric("Routage", result["route"].replace("_", " ").title())
    c4.metric("Confiance de routage", f'{result["confidence"]:.0%}')
    if result["needs_human_review"]:
        st.warning("Une revue humaine est requise avant toute décision finale.")
    else:
        st.success("Le prototype a produit une orientation automatique sur ce cas synthétique.")
    st.subheader("Explication")
    st.write(result["explanation"])
    if result.get("error_states"):
        st.warning("États de contrôle : " + ", ".join(result["error_states"]))
    st.subheader("Analyse multimodale — statut vision")
    vision = result.get("vision", {})
    if vision.get("model_available"):
        st.success(f"Modèle vision actif — images avec détections : {vision.get('images_with_detections', 0)}")
    else:
        st.info("Aucun poids YOLO entraîné installé : les images sont contrôlées techniquement, mais la reconnaissance des dommages est renvoyée à un expert humain.")
    with st.expander("Détails du moteur de vision"):
        st.json(vision)
    st.subheader("Contract RAG — clauses récupérées")
    st.dataframe(result.get("contract_retrieval", []), use_container_width=True)
    if result.get("fraud_model"):
        st.success(f"Modèle fraude ML actif : {result['fraud_model']['fraud_probability']:.0%} — indicateur de triage uniquement")
    else:
        st.info("Aucun modèle ML compatible avec les champs de ce dossier : le score affiché utilise les règles explicables. Le modèle Kaggle est une expérience hors ligne, non connecté aux dossiers VeriClaim.")
    if result.get("fraud_signals"):
        st.subheader("Indicateurs de fraude explicables")
        for signal in result["fraud_signals"]:
            st.warning(signal)
    left, right = st.columns(2)
    with left:
        st.subheader("EvidenceStore")
        st.json(result["evidence_store"])
    with right:
        st.subheader("Clauses contractuelles citées")
        contract_evidence = [e for e in result["evidence_store"]["evidences"] if e["source_type"] == "contract"]
        if contract_evidence:
            for ev in contract_evidence:
                st.markdown(f"**{ev['attributes'].get('clause_id')}** — {ev['claim']}")
        else:
            st.write("Aucune clause récupérée.")
        st.subheader("Contrôles et limites")
        st.json(result["evidence_store"]["consistency"])
        st.json(result["metrics"])
        st.subheader("Audit de cohérence des citations")
        st.json(result.get("consistency_audit", {}))
    st.subheader("Arbitre aveugle — décision sur EvidenceStore uniquement")
    st.json(result.get("arbitration", {}))
    st.subheader("Projet de lettre (brouillon)")
    letter = result.get("draft_letter", {})
    st.write("**" + letter.get("subject", "") + "**")
    st.write(letter.get("body", ""))
    st.download_button("Télécharger la décision JSON", json.dumps(result, indent=2, ensure_ascii=False),
                       file_name=f'{result["claim_id"]}-decision.json', mime="application/json")

st.divider()
st.caption("Prototype de hackathon sur données synthétiques. La détection visuelle YOLO et le modèle fraude ML sont optionnels et ne sont actifs que si des poids/modèles entraînés sont installés. Les résultats ne constituent pas une décision d'assurance réelle.")
