"""Local browser dashboard. Start with: python -m streamlit run app.py"""
from __future__ import annotations

import csv
import io
import json
from pathlib import Path

import streamlit as st

from job_assistant.apply.packet import prepare_application
from job_assistant.config import load_config
from job_assistant.jobs.search import linkedin_search_links, normalize_jobs, search_jobs
from job_assistant.jobs.sources import fetch_all
from job_assistant.llm import get_llm
from job_assistant.models import Job, UserProfile
from job_assistant.notify import build_digest
from job_assistant.profile import import_profile
from job_assistant.storage import STATUSES, Tracker
from job_assistant.web import profile_from_uploads, safe_url


def csv_text(apps) -> str:
    buffer = io.StringIO(newline="")
    fields = ["job_id", "job_title", "company", "status", "url", "created_at", "applied_at"]
    writer = csv.DictWriter(buffer, fieldnames=fields)
    writer.writeheader()
    for app in apps:
        writer.writerow({key: getattr(app, key) for key in fields})
    return buffer.getvalue()


def download_files(app) -> None:
    for label, value in [("Resume PDF", app.resume_pdf), ("Resume DOCX", app.resume_docx),
                         ("Cover letter", app.cover_letter_path), ("Application packet", app.packet_path)]:
        if value and Path(value).is_file():
            path = Path(value)
            st.download_button(label, path.read_bytes(), file_name=path.name,
                               key=f"download-{app.job_id}-{label}")


def main() -> None:
    st.set_page_config(page_title="Personal Job Assistant", page_icon="💼", layout="wide")
    cfg = load_config()
    st.title("Personal Job Assistant")
    st.caption("Find a role. Tailor your resume. Keep every application in one place.")
    st.info("Semi-auto workflow: prepare your files here, submit on the employer's page, "
            "then mark the application as applied in the tracker.")

    if "profile" not in st.session_state:
        path = Path(cfg.profile_path)
        st.session_state.profile = UserProfile.load(str(path)) if path.exists() else None
    if "jobs" not in st.session_state:
        path = Path("data/jobs/latest.json")
        try:
            st.session_state.jobs = [Job.from_dict(d) for d in json.loads(path.read_text(encoding="utf-8"))]
        except (OSError, ValueError, TypeError):
            st.session_state.jobs = []

    with st.sidebar:
        st.header("Your preferences")
        roles = st.text_input("Roles (comma-separated)", ", ".join(cfg.preferences.roles))
        locations = st.text_input("Locations (comma-separated)", ", ".join(cfg.preferences.locations))
        cfg.preferences.roles = [r.strip() for r in roles.split(",") if r.strip()]
        cfg.preferences.locations = [r.strip() for r in locations.split(",") if r.strip()]
        cfg.preferences.seniority = st.multiselect(
            "Experience", ["any", "intern", "fresher", "junior", "mid", "senior", "lead"],
            default=cfg.preferences.seniority)
        cfg.preferences.remote_ok = st.checkbox("Include remote roles", value=cfg.preferences.remote_ok)
        limit = st.slider("Results to display", 5, 100, 25)
        engines = {"Free templates (no key)": "template", "Local AI — Ollama": "ollama",
                   "OpenAI (paid API, optional)": "openai"}
        selected = st.selectbox("Resume engine", list(engines), index=0)
        cfg.llm.provider = engines[selected]
        if cfg.llm.provider == "ollama":
            cfg.llm.ollama_model = st.text_input("Installed Ollama model", cfg.llm.ollama_model)
        elif cfg.llm.provider == "openai":
            st.caption("Uses OPENAI_API_KEY from your local .env. API charges may apply.")
        with st.expander("Job sources"):
            choices = ["remotive", "remoteok", "arbeitnow", "jobicy", "himalayas",
                       "workingnomads", "weworkremotely"]
            cfg.preferences.sources = st.multiselect("Public feeds", choices,
                                                     default=[s for s in cfg.preferences.sources if s in choices])
            for field, label in [("greenhouse_boards", "Greenhouse boards"),
                                 ("lever_boards", "Lever boards"), ("ashby_boards", "Ashby boards")]:
                value = st.text_input(label, ", ".join(getattr(cfg.preferences, field)))
                setattr(cfg.preferences, field, [s.strip() for s in value.split(",") if s.strip()])
        st.caption("Local, single-user dashboard. Profile and tracker are stored on this PC.")

    profile_tab, search_tab, tracker_tab = st.tabs(["My profile", "Find & prepare", "Application tracker"])
    with profile_tab:
        st.subheader("Start with your resume")
        resume = st.file_uploader("Resume", type=["pdf", "docx", "txt", "md"])
        linkedin = st.file_uploader("LinkedIn data-export ZIP (optional)", type=["zip"])
        if st.button("Import files"):
            try:
                st.session_state.profile = profile_from_uploads(
                    resume.name if resume else "", resume.getvalue() if resume else b"",
                    linkedin.getvalue() if linkedin else b"")
                st.success("Imported. Review the fields below, then save your profile.")
            except Exception as exc:
                st.error(str(exc))
        if st.button("Try a sample profile"):
            sample = Path("examples/resume.txt").read_text(encoding="utf-8")
            st.session_state.profile = import_profile(None, sample)
            st.success("Sample Candidate loaded. This is synthetic demonstration data.")
        profile = st.session_state.profile
        if profile:
            with st.form("profile-details"):
                name = st.text_input("Name", profile.name)
                email = st.text_input("Email", profile.email)
                phone = st.text_input("Phone", profile.phone)
                location = st.text_input("Current location", profile.location)
                linkedin_url = st.text_input("LinkedIn profile URL", profile.links.get("linkedin", ""))
                text = st.text_area("Resume text — review before tailoring", profile.resume_text, height=260)
                if st.form_submit_button("Save profile"):
                    profile.name, profile.email, profile.phone = name, email, phone
                    profile.location, profile.resume_text = location, text
                    profile.links["linkedin"] = safe_url(linkedin_url)
                    Path(cfg.profile_path).parent.mkdir(parents=True, exist_ok=True)
                    profile.save(cfg.profile_path)
                    st.success("Profile saved locally.")
            st.caption(f"{len(profile.skills)} detected skills · {len(profile.experiences)} LinkedIn positions")

    with search_tab:
        st.subheader("Discover jobs")
        if st.button("Search live jobs", type="primary"):
            if not cfg.preferences.roles:
                st.error("Enter at least one role in the sidebar.")
            else:
                with st.spinner("Searching public feeds and company boards…"):
                    raw = fetch_all(cfg.preferences)
                    st.session_state.jobs = search_jobs(raw, cfg.preferences, st.session_state.profile)
                st.success(f"Fetched {len(raw)} postings; {len(st.session_state.jobs)} match your preferences.")
        with st.expander("Add a job you found on LinkedIn or another site"):
            with st.form("manual-job"):
                title = st.text_input("Job title")
                company = st.text_input("Company")
                url = st.text_input("Job / apply URL")
                job_location = st.text_input("Job location", "India")
                description = st.text_area("Paste the job description", height=180)
                if st.form_submit_button("Add job"):
                    if not (title.strip() and company.strip() and safe_url(url) and description.strip()):
                        st.error("Provide a title, company, HTTP(S) job link, and job description.")
                    else:
                        job = normalize_jobs([Job(title=title, company=company, url=url,
                                                  location=job_location, description=description,
                                                  source="manual")])[0]
                        st.session_state.jobs = [job] + [j for j in st.session_state.jobs if j.id != job.id]
                        st.success("Job added.")
        with st.expander("LinkedIn and other search links"):
            for link in linkedin_search_links(cfg.preferences):
                st.link_button(f"{link['platform']} · {link['query']}", link["url"])
        jobs = st.session_state.jobs
        if jobs:
            job = st.selectbox("Choose a job", jobs[:limit], format_func=lambda j: f"{j.title} @ {j.company}")
            st.write(f"**{job.company}** · {job.location} · {job.seniority} · {job.source}")
            if safe_url(job.url):
                st.link_button("View job / apply on employer's site", job.url)
            with st.expander("Job description"):
                st.text(job.description or "Open the job link for the full description.")
            if st.button("Prepare tailored application"):
                if not st.session_state.profile:
                    st.error("Import a resume or load the sample profile first.")
                else:
                    with st.spinner("Preparing resume and application files…"):
                        app = prepare_application(job, st.session_state.profile, cfg.preferences,
                                                  get_llm(cfg), cfg.apply.out_dir, cfg.apply.mode)
                        with Tracker(cfg.storage.db_path) as tracker:
                            tracker.upsert(app)
                        build_digest([app], cfg.notify.digest_path, linkedin_search_links(cfg.preferences))
                    st.session_state.latest_application = app
                    st.success("Application prepared. Download the files and submit via the job link.")
            if st.session_state.get("latest_application"):
                app = st.session_state.latest_application
                st.write(f"**Prepared: {app.job_title} @ {app.company}**")
                st.write(app.tailored_summary)
                st.caption("Missing JD keywords (not added as claimed skills): " +
                           (", ".join(app.keywords_missing) or "None detected"))
                download_files(app)
        else:
            st.caption("Search live jobs or paste a job description to begin.")

    with tracker_tab:
        with Tracker(cfg.storage.db_path) as tracker:
            apps = tracker.list()
            stats = tracker.stats()
        cols = st.columns(3)
        cols[0].metric("Prepared", stats.get("prepared", 0))
        cols[1].metric("Applied", stats.get("applied", 0))
        cols[2].metric("Interview", stats.get("interview", 0))
        if apps:
            st.dataframe([{k: getattr(a, k) for k in ["job_title", "company", "status", "url", "applied_at"]}
                          for a in apps], hide_index=True, use_container_width=True,
                         column_config={"url": st.column_config.LinkColumn("Job link")})
            st.download_button("Export tracker CSV", csv_text(apps), "applications.csv", "text/csv")
            selected_app = st.selectbox("Update an application", apps,
                                       format_func=lambda a: f"{a.job_title} @ {a.company} [{a.status}]")
            status = st.selectbox("New status", STATUSES, index=STATUSES.index(selected_app.status))
            notes = st.text_input("Notes", selected_app.notes)
            if st.button("Save status"):
                with Tracker(cfg.storage.db_path) as tracker:
                    tracker.set_status(selected_app.job_id, status, notes)
                st.rerun()
        else:
            st.caption("Your prepared applications and submitted-job links will appear here.")


if __name__ == "__main__":
    main()
