"""
Recruiter Dashboard — Streamlit UI.

Run with:  streamlit run app.py

Pages (sidebar):
  • Dashboard        — pipeline metrics
  • Upload & Screen   — upload a resume and run the full AI pipeline live
  • Candidates        — searchable list of everyone screened
  • Candidate Detail  — recruiter review: edit fields, override, schedule (Step 9)
  • Inbox             — pull resumes from a live email inbox (Step 1)
  • Job Description    — view / edit the JD everyone is matched against

The UI is intentionally plain — the focus of this project is the pipeline
functionality, not visual polish.
"""
import json
from pathlib import Path

import pandas as pd
import streamlit as st

from core import db, pipeline
from core.config import config
from core import matcher

st.set_page_config(page_title="Resume Screening AI", layout="wide")

STATUS_OPTIONS = ["New", "Shortlisted", "Manual Review", "Rejected", "Interview Scheduled"]
REC_OPTIONS = ["Shortlist", "Review", "Reject"]


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _save_upload(uploaded_file) -> str:
    """Persist a Streamlit uploaded file to disk and return its path."""
    Path(config.UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
    dest = Path(config.UPLOAD_DIR) / uploaded_file.name
    dest.write_bytes(uploaded_file.getbuffer())
    return str(dest)


def _go_to_candidate(cid):
    st.session_state["page"] = "Candidate Detail"
    st.session_state["candidate_id"] = cid


# --------------------------------------------------------------------------- #
# Pages
# --------------------------------------------------------------------------- #
def page_dashboard():
    st.title("📊 Recruitment Dashboard")
    s = db.stats()
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Total candidates", s["total"])
    c2.metric("Shortlisted", s["shortlisted"])
    c3.metric("Manual Review", s["review"])
    c4.metric("Interviews", s["interviews"])
    c5.metric("Rejected", s["rejected"])

    st.caption(f"AI provider: **{config.AI_PROVIDER}**  |  "
               f"Shortlist ≥ {config.SHORTLIST_THRESHOLD}  |  "
               f"Review ≥ {config.REVIEW_THRESHOLD}")

    rows = db.list_candidates()
    if not rows:
        st.info("No candidates yet. Go to **Upload & Screen** to process a resume.")
        return

    df = pd.DataFrame(rows)
    st.subheader("Candidates by status")
    st.bar_chart(df["application_status"].value_counts())

    st.subheader("Top candidates by match score")
    top = df.sort_values("match_score", ascending=False).head(10)
    st.dataframe(
        top[["id", "candidate_name", "match_score", "recommendation", "application_status"]],
        use_container_width=True, hide_index=True,
    )


def page_upload():
    st.title("📤 Upload & Screen a Resume")
    st.write("Upload a **PDF or DOCX** resume. The pipeline will extract text, "
             "parse it with AI, score it against the Job Description, store it, and "
             "auto-schedule an interview if it's shortlisted.")

    auto = st.checkbox("Auto-schedule interview if shortlisted", value=True)
    files = st.file_uploader("Resume file(s)", type=["pdf", "docx"],
                             accept_multiple_files=True)

    if st.button("🚀 Run screening", disabled=not files):
        for uf in files:
            with st.spinner(f"Processing {uf.name}…"):
                path = _save_upload(uf)
                res = pipeline.process_resume(
                    path, filename=uf.name, mimetype=uf.type,
                    email_meta={"sender_name": "Manual Upload"},
                    auto_schedule=auto,
                )
            if res["ok"]:
                st.success(f"✅ {res['name']} — score {res['score']}/100 → "
                           f"**{res['status']}** (AI: {res['recommendation']})")
                if res.get("duplicate_of"):
                    st.warning(f"⚠️ Possible duplicate of candidate #{res['duplicate_of']}")
                if res.get("data_quality"):
                    st.warning("Data quality flags: " + ", ".join(res["data_quality"]))
                if res.get("interview_at"):
                    st.info(f"📅 Interview scheduled for {res['interview_at']}")
                st.button(f"View candidate #{res['candidate_id']}",
                          key=f"view_{res['candidate_id']}",
                          on_click=_go_to_candidate, args=(res["candidate_id"],))
            else:
                st.error(f"❌ {uf.name}: {res.get('error')}")


def page_candidates():
    st.title("👥 Candidates")
    col1, col2 = st.columns([1, 3])
    status_filter = col1.selectbox("Filter by status", ["All"] + STATUS_OPTIONS)
    rows = db.list_candidates(status=None if status_filter == "All" else status_filter)

    if not rows:
        st.info("No candidates match this filter.")
        return

    df = pd.DataFrame(rows)
    view = df[["id", "candidate_name", "match_score", "recommendation",
               "application_status", "current_role", "experience_years", "email"]]
    st.dataframe(view, use_container_width=True, hide_index=True)

    st.subheader("Open a candidate")
    ids = df["id"].tolist()
    labels = {r["id"]: f"#{r['id']} — {r['candidate_name']} ({r['match_score']})"
              for r in rows}
    chosen = st.selectbox("Select", ids, format_func=lambda i: labels[i])
    if st.button("Open candidate detail"):
        _go_to_candidate(chosen)
        st.rerun()


def page_candidate_detail():
    cid = st.session_state.get("candidate_id")
    st.title("🧑‍💼 Candidate Review")
    if not cid:
        st.info("Pick a candidate from the **Candidates** page first.")
        return

    c = db.get_candidate(cid)
    if not c:
        st.error("Candidate not found.")
        return

    # --- Header ---
    st.header(f"#{c['id']} — {c['candidate_name']}")
    m1, m2, m3 = st.columns(3)
    m1.metric("Match score", f"{c['match_score']}/100" if c['match_score'] is not None else "—")
    m2.metric("AI recommendation", c["recommendation"] or "—")
    m3.metric("Status", c["application_status"])

    if c.get("duplicate_of"):
        st.warning(f"⚠️ Flagged as possible duplicate of candidate #{c['duplicate_of']}.")

    # --- AI summary & match ---
    with st.expander("🤖 AI Evaluation", expanded=True):
        st.write(c.get("ai_summary") or "—")
        st.write(f"**Relevant experience:** {c.get('relevant_experience') or '—'}")
        st.write(f"**Potential concerns:** {c.get('potential_concerns') or '—'}")
        colA, colB = st.columns(2)
        colA.write("**Matching skills**")
        colA.write(", ".join(c["matching_skills"]) or "—")
        colB.write("**Missing skills**")
        colB.write(", ".join(c["missing_skills"]) or "—")

    # --- Parsed profile ---
    with st.expander("📄 Parsed Resume Data"):
        st.json({
            "email": c["email"], "phone": c["phone"], "location": c["location"],
            "experience_years": c["experience_years"],
            "current_role": c["current_role"], "current_company": c["current_company"],
            "education": c["education"],
            "technical_skills": c["technical_skills"], "soft_skills": c["soft_skills"],
            "certifications": c["certifications"], "languages": c["languages"],
            "projects": c["projects"], "linkedin": c["linkedin"],
        })
        if c.get("resume_path") and Path(c["resume_path"]).exists():
            with open(c["resume_path"], "rb") as f:
                st.download_button("⬇️ Download original resume", f,
                                   file_name=c["resume_filename"] or "resume")

    # --- Recruiter review form (Step 9) ---
    st.subheader("✏️ Recruiter Review — edit, override, add notes")
    with st.form("review_form"):
        name = st.text_input("Candidate name", c["candidate_name"] or "")
        email = st.text_input("Email", c["email"] or "")
        phone = st.text_input("Phone", c["phone"] or "")
        role = st.text_input("Current role", c["current_role"] or "")
        exp = st.number_input("Experience (years)", value=float(c["experience_years"] or 0),
                              step=0.5)
        rec = st.selectbox("Override recommendation", REC_OPTIONS,
                           index=REC_OPTIONS.index(c["recommendation"])
                           if c["recommendation"] in REC_OPTIONS else 1)
        status = st.selectbox("Application status", STATUS_OPTIONS,
                              index=STATUS_OPTIONS.index(c["application_status"])
                              if c["application_status"] in STATUS_OPTIONS else 0)
        notes = st.text_area("Recruiter notes", c["recruiter_notes"] or "")
        if st.form_submit_button("💾 Save changes"):
            db.update_candidate(cid, {
                "candidate_name": name, "email": email, "phone": phone,
                "current_role": role, "experience_years": exp,
                "recommendation": rec, "application_status": status,
                "recruiter_notes": notes,
            })
            db.log_activity(cid, "recruiter_edit", f"status={status}")
            st.success("Saved.")
            st.rerun()

    # --- Actions ---
    st.subheader("⚡ Actions")
    a1, a2 = st.columns(2)
    with a1:
        if st.button("📅 Schedule interview now"):
            res = pipeline.schedule_interview(cid)
            st.success(f"Interview scheduled for {res['interview_at']}. "
                       f"Email: {res['email'].get('provider', 'n/a')}.")
            st.rerun()
    with a2:
        if st.button("💡 Generate interview questions (AI)"):
            qs = matcher.interview_questions(
                c["current_role"], c["technical_skills"], c["missing_skills"])
            for i, q in enumerate(qs, 1):
                st.write(f"{i}. {q}")

    # --- Activity log ---
    with st.expander("🕓 Activity log"):
        for ev in db.get_activity(cid):
            st.text(f"{ev['created_at']}  {ev['event']}  {ev['detail']}")


def page_inbox():
    st.title("📥 Recruitment Inbox")
    if not config.IMAP_ENABLED:
        st.warning("IMAP is disabled. Set `IMAP_ENABLED=true` and IMAP_* values in "
                   "`.env` to poll a real inbox. For demos, use **Upload & Screen**.")
    if st.button("🔄 Poll inbox now"):
        from core import inbox
        with st.spinner("Checking inbox…"):
            attachments = inbox.poll_inbox()
        if not attachments:
            st.info("No new emails with supported attachments.")
        for att in attachments:
            res = pipeline.process_resume(
                att["path"], filename=att["filename"], mimetype=att["mimetype"],
                email_meta=att)
            if res["ok"]:
                st.success(f"{res['name']} — {res['score']}/100 → {res['status']}")
            else:
                st.error(f"{att['filename']}: {res.get('error')}")


def page_job_description():
    st.title("📝 Job Description")
    st.caption("Every resume is matched against this JD (Step 4).")
    current = pipeline.load_job_description()
    edited = st.text_area("Job description (Markdown)", current, height=400)
    if st.button("💾 Save job description"):
        Path(config.JOB_DESC_FILE).write_text(edited, encoding="utf-8")
        st.success("Saved. New uploads will be matched against this JD.")


# --------------------------------------------------------------------------- #
# Router
# --------------------------------------------------------------------------- #
PAGES = {
    "Dashboard": page_dashboard,
    "Upload & Screen": page_upload,
    "Candidates": page_candidates,
    "Candidate Detail": page_candidate_detail,
    "Inbox": page_inbox,
    "Job Description": page_job_description,
}

st.sidebar.title("Resume Screening AI")
if "page" not in st.session_state:
    st.session_state["page"] = "Dashboard"

choice = st.sidebar.radio("Navigate", list(PAGES.keys()),
                          index=list(PAGES.keys()).index(st.session_state["page"]))
st.session_state["page"] = choice
st.sidebar.divider()
st.sidebar.caption("Task 3 — AI Resume Screening & Interview Scheduling")

PAGES[choice]()
