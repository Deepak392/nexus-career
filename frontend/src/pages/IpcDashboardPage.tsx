import { useEffect, useState } from "react";
import { useLocation } from "react-router-dom";

import PageControls from "../components/PageControls";
import { usePagedRequest } from "../hooks/usePagedRequest";
import { getApiErrorMessage } from "../services/auth";
import {
  approveOpportunity,
  getPendingCompanies,
  getPendingOpportunities,
  rejectCompany,
  rejectOpportunity,
  verifyCompany,
} from "../services/workflow";
import {
  downloadAlumniGraduationProof,
  getPendingAlumniVerifications,
  rejectAlumniProfile,
  verifyAlumniProfile,
  type AlumniProfile,
} from "../services/alumni";
import "./WorkflowPages.css";

export default function IpcDashboardPage() {
  const { hash } = useLocation();
  useEffect(() => {
    if (hash) document.getElementById(hash.slice(1))?.scrollIntoView();
  }, [hash]);
  const companyQueue = usePagedRequest(getPendingCompanies);
  const opportunityQueue = usePagedRequest(getPendingOpportunities);
  const alumniQueue = usePagedRequest(getPendingAlumniVerifications);
  const companies = companyQueue.data?.results ?? [];
  const opportunities = opportunityQueue.data?.results ?? [];
  const alumniProfiles = alumniQueue.data?.results ?? [];
  const [companyReasons, setCompanyReasons] = useState<Record<number, string>>({});
  const [opportunityReasons, setOpportunityReasons] = useState<Record<number, string>>({});
  const [alumniReasons, setAlumniReasons] = useState<Record<number, string>>({});
  const [busyKey, setBusyKey] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  function refreshQueues() {
    companyQueue.reload();
    opportunityQueue.reload();
    alumniQueue.reload();
  }

  async function performAction(
    key: string,
    action: () => Promise<unknown>,
    message: string
  ) {
    setBusyKey(key);
    setError("");
    setNotice("");
    try {
      await action();
      setNotice(message);
      refreshQueues();
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setBusyKey("");
    }
  }

  async function downloadProof(profile: AlumniProfile) {
    setBusyKey(`alumni-proof-${profile.id}`);
    setError("");
    try {
      const blob = await downloadAlumniGraduationProof(profile.id);
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `alumni-graduation-proof-${profile.id}.pdf`;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setBusyKey("");
    }
  }

  return (
    <section className="workflow-page">
      <header className="workflow-header">
        <div>
          <p className="workflow-eyebrow">IPC ADMINISTRATION</p>
          <h1>Approval dashboard</h1>
          <p className="workflow-subtitle">Verify companies and review job or internship submissions.</p>
        </div>
        <button className="workflow-button secondary" onClick={refreshQueues}>Refresh queues</button>
      </header>

      {error && <div className="workflow-alert error" role="alert">{error}</div>}
      {notice && <div className="workflow-alert success" role="status">{notice}</div>}

      <div className="workflow-stat-grid">
        <div className="workflow-stat"><span>Companies awaiting verification</span><strong>{companyQueue.data?.count ?? "?"}</strong></div>
        <div className="workflow-stat"><span>Opportunities awaiting approval</span><strong>{opportunityQueue.data?.count ?? "?"}</strong></div>
      </div>

      <section className="workflow-panel" id="companies">
        <div className="workflow-panel-heading">
          <div><h2>Company verification</h2><p>Review company details before recruiters can submit opportunities.</p></div>
        </div>
        {companyQueue.error ? <p className="workflow-alert error" role="alert">{companyQueue.error}</p> : companyQueue.loading ? <p role="status">Loading?</p> : companies.length === 0 ? (
          <div className="workflow-empty">No companies are waiting for verification.</div>
        ) : (
          <div className="workflow-list">
            {companies.map((company) => (
              <article className="workflow-list-card" key={company.id}>
                <div className="workflow-list-main">
                  <div className="workflow-list-title"><h3>{company.name}</h3><span className="workflow-status pending">PENDING</span></div>
                  <p>{company.industry} · {company.contact_email} · {company.contact_phone || "No phone provided"}</p>
                  {company.website && <a href={company.website} target="_blank" rel="noreferrer">{company.website}</a>}
                  {company.description && <p>{company.description}</p>}
                  <label className="workflow-inline-field">
                    Rejection reason
                    <input
                      value={companyReasons[company.id] ?? ""}
                      onChange={(event) => setCompanyReasons({ ...companyReasons, [company.id]: event.target.value })}
                      placeholder="Explain what needs to be corrected"
                    />
                  </label>
                </div>
                <div className="workflow-actions">
                  <button
                    className="workflow-button"
                    disabled={busyKey !== ""}
                    onClick={() => void performAction(`company-${company.id}`, () => verifyCompany(company.id), `${company.name} verified.`)}
                  >{busyKey === `company-${company.id}` ? "Verifying..." : "Verify company"}</button>
                  <button
                    className="workflow-button danger"
                    disabled={busyKey !== "" || (companyReasons[company.id] ?? "").trim().length < 5}
                    onClick={() => void performAction(`company-reject-${company.id}`, () => rejectCompany(company.id, companyReasons[company.id].trim()), `${company.name} rejected.`)}
                  >Reject</button>
                </div>
              </article>
            ))}
          </div>
        )}
        <PageControls label="Company verification pages" page={companyQueue.page} previous={Boolean(companyQueue.data?.previous)} next={Boolean(companyQueue.data?.next)} disabled={companyQueue.loading || busyKey !== ""} onChange={companyQueue.setPage} />
      </section>

      <section className="workflow-panel" id="alumni">
        <div className="workflow-panel-heading">
          <div><h2>Alumni verification</h2><p>Review graduation evidence before alumni become visible in the student referral directory.</p></div>
          <span className="workflow-status pending">{alumniQueue.data?.count ?? "?"} PENDING</span>
        </div>
        {alumniQueue.error ? <p className="workflow-alert error" role="alert">{alumniQueue.error}</p> : alumniQueue.loading ? <p role="status">Loading?</p> : alumniProfiles.length === 0 ? (
          <div className="workflow-empty">No alumni profiles are awaiting verification.</div>
        ) : (
          <div className="workflow-list">
            {alumniProfiles.map((profile) => (
              <article className="workflow-list-card" key={profile.id}>
                <div className="workflow-list-main">
                  <div className="workflow-list-title">
                    <h3>{profile.full_name}</h3>
                    <span className="workflow-status pending">PENDING</span>
                  </div>
                  <p>{profile.email} · {profile.department} · {profile.degree_programme} · Class of {profile.graduation_year}</p>
                  <p>{[profile.designation, profile.current_company, profile.industry].filter(Boolean).join(" · ") || "Professional details not provided"}</p>
                  <p>Registered {new Date(profile.created_at).toLocaleDateString()}</p>
                  <label className="workflow-inline-field">
                    Rejection reason
                    <input
                      value={alumniReasons[profile.id] ?? ""}
                      onChange={(event) => setAlumniReasons({ ...alumniReasons, [profile.id]: event.target.value })}
                      placeholder="Explain why the proof is insufficient"
                    />
                  </label>
                </div>
                <div className="workflow-actions">
                  <button
                    className="workflow-button secondary"
                    disabled={busyKey !== ""}
                    onClick={() => void downloadProof(profile)}
                  >{busyKey === `alumni-proof-${profile.id}` ? "Downloading..." : "View graduation proof"}</button>
                  <button
                    className="workflow-button"
                    disabled={busyKey !== ""}
                    onClick={() => void performAction(`alumni-verify-${profile.id}`, () => verifyAlumniProfile(profile.id), `${profile.full_name} verified.`)}
                  >{busyKey === `alumni-verify-${profile.id}` ? "Verifying..." : "Verify alumni"}</button>
                  <button
                    className="workflow-button danger"
                    disabled={busyKey !== "" || (alumniReasons[profile.id] ?? "").trim().length < 10}
                    onClick={() => void performAction(`alumni-reject-${profile.id}`, () => rejectAlumniProfile(profile.id, alumniReasons[profile.id].trim()), `${profile.full_name} rejected.`)}
                  >Reject</button>
                </div>
              </article>
            ))}
          </div>
        )}
        <PageControls label="Alumni verification pages" page={alumniQueue.page} previous={Boolean(alumniQueue.data?.previous)} next={Boolean(alumniQueue.data?.next)} disabled={alumniQueue.loading || busyKey !== ""} onChange={alumniQueue.setPage} />
      </section>

      <section className="workflow-panel" id="openings">
        <div className="workflow-panel-heading">
          <div><h2>Opportunity approval</h2><p>Only submissions from verified companies can be published.</p></div>
        </div>
        {opportunityQueue.error ? <p className="workflow-alert error" role="alert">{opportunityQueue.error}</p> : opportunityQueue.loading ? <p role="status">Loading?</p> : opportunities.length === 0 ? (
          <div className="workflow-empty">No opportunities are waiting for approval.</div>
        ) : (
          <div className="workflow-list">
            {opportunities.map((item) => (
              <article className="workflow-list-card" key={item.id}>
                <div className="workflow-list-main">
                  <div className="workflow-list-title"><h3>{item.title}</h3><span className="workflow-status pending">PENDING APPROVAL</span></div>
                  <p>{item.company_name} · {item.opportunity_type} · {item.location}</p>
                  <p>{item.description}</p>
                  <p>Deadline: {new Date(item.application_deadline).toLocaleString()}</p>
                  {item.required_skills.length > 0 && <p>Skills: {item.required_skills.join(", ")}</p>}
                  <label className="workflow-inline-field">
                    Rejection reason
                    <input
                      value={opportunityReasons[item.id] ?? ""}
                      onChange={(event) => setOpportunityReasons({ ...opportunityReasons, [item.id]: event.target.value })}
                      placeholder="Explain why this listing is rejected"
                    />
                  </label>
                </div>
                <div className="workflow-actions">
                  <button
                    className="workflow-button"
                    disabled={busyKey !== ""}
                    onClick={() => void performAction(`approve-${item.id}`, () => approveOpportunity(item.id), `${item.title} approved and published.`)}
                  >{busyKey === `approve-${item.id}` ? "Approving..." : "Approve and publish"}</button>
                  <button
                    className="workflow-button danger"
                    disabled={busyKey !== "" || (opportunityReasons[item.id] ?? "").trim().length < 5}
                    onClick={() => void performAction(`reject-${item.id}`, () => rejectOpportunity(item.id, opportunityReasons[item.id].trim()), `${item.title} rejected.`)}
                  >Reject</button>
                </div>
              </article>
            ))}
          </div>
        )}
        <PageControls label="Opportunity approval pages" page={opportunityQueue.page} previous={Boolean(opportunityQueue.data?.previous)} next={Boolean(opportunityQueue.data?.next)} disabled={opportunityQueue.loading || busyKey !== ""} onChange={opportunityQueue.setPage} />
      </section>
    </section>
  );
}
