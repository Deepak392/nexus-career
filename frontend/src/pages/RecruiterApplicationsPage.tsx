import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";

import PageControls from "../components/PageControls";
import { useAuth } from "../context/AuthContext";
import { usePagedRequest } from "../hooks/usePagedRequest";
import { getApiErrorMessage } from "../services/auth";
import { downloadApplicationResume, getRecruiterApplications, reviewApplication, type RecruiterApplication } from "../services/workflow";
import "./WorkflowPages.css";

function statusLabel(status: string) {
  return status.toLowerCase().replaceAll("_", " ");
}

function ApplicationReviewForm({ item, disabled, onReview }: {
  item: RecruiterApplication;
  disabled: boolean;
  onReview: (id: number, status: string, note: string) => void;
}) {
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    onReview(item.id, String(form.get("status")), String(form.get("note")));
  }

  return (
    <form className="workflow-list-main" onSubmit={submit}>
      <label className="workflow-inline-field">Update status
        <select name="status" defaultValue="" required disabled={disabled}>
          <option value="" disabled>Choose a status</option>
          {item.allowed_statuses.map((status) => <option key={status} value={status}>{statusLabel(status)}</option>)}
        </select>
      </label>
      <label className="workflow-inline-field">Note for the applicant (optional)
        <textarea name="note" rows={2} maxLength={500} disabled={disabled} />
      </label>
      <button className="workflow-button" type="submit" disabled={disabled}>Save status</button>
    </form>
  );
}

export default function RecruiterApplicationsPage() {
  const { user } = useAuth();
  const applications = usePagedRequest(getRecruiterApplications, user?.id);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  async function review(id: number, status: string, note: string) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await reviewApplication(id, status, note);
      setNotice("Application status updated and the student has been notified.");
      applications.reload();
    } catch (requestError) {
      setError(getApiErrorMessage(requestError));
    } finally {
      setBusy(false);
    }
  }

  async function download(id: number) {
    setBusy(true);
    setError("");
    try {
      const url = URL.createObjectURL(await downloadApplicationResume(id));
      const link = document.createElement("a");
      link.href = url;
      link.download = `application-${id}-resume.pdf`;
      link.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (requestError) {
      setError(getApiErrorMessage(requestError));
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="workflow-page">
      <header className="workflow-header">
        <div><h1>Applicants</h1><p>Review applications to your verified company’s listings.</p></div>
        <Link to="/recruiter">Back to recruiter dashboard</Link>
      </header>
      {(error || applications.error) && <p className="workflow-alert error" role="alert">{error || applications.error}</p>}
      {notice && <p className="workflow-alert success" role="status">{notice}</p>}
      {applications.loading && <p role="status">Loading applications…</p>}
      {applications.data?.count === 0 && <p className="workflow-empty">No applications are available for review.</p>}
      <div className="workflow-list">
        {applications.data?.results.map((item) => (
          <article className="workflow-list-card" key={item.id}>
            <div className="workflow-list-main">
              <h2>{item.student_name || item.student_username}</h2>
              <p>{item.opportunity_title} · {statusLabel(item.status)}</p>
              <p>Submitted {new Date(item.submitted_at).toLocaleString()}</p>
              <button className="workflow-button secondary" type="button" disabled={busy || !item.has_resume} onClick={() => void download(item.id)}>Download submitted resume</button>
            </div>
            {item.allowed_statuses?.length > 0 && <ApplicationReviewForm item={item} disabled={busy} onReview={(id, status, note) => void review(id, status, note)} />}
          </article>
        ))}
      </div>
      <PageControls label="Applicant pages" page={applications.page} previous={Boolean(applications.data?.previous)} next={Boolean(applications.data?.next)} disabled={applications.loading || busy} onChange={applications.setPage} />
    </main>
  );
}
