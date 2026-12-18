import { useEffect, useState, type FormEvent } from "react";
import { ArrowUpRight, Radar } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { authenticatedRequest, getApiErrorMessage } from "../services/auth";
import "./RadarPage.css";

const linkLabels = {
  active: "Apply link found",
  closed: "Job closed",
  missing: "Page missing",
  unknown: "Link inconclusive",
  stale: "Recheck needed",
  mismatch: "Employer batch conflict",
  unchecked: "Link unchecked",
};
const deadlineLabels = {
  FIXED: "Fixed application deadline",
  ROLLING: "Rolling applications",
  UNDISCLOSED: "Deadline not disclosed",
};
type Job = {
  deadline_type: keyof typeof deadlineLabels;
  verification?: {
    state: keyof typeof linkLabels;
    checked_at: string | null;
    expired: boolean;
    mismatch: boolean;
    blocked: boolean;
  };
  suggestions?: Partial<
    Record<
      | "title"
      | "company"
      | "location"
      | "kind"
      | "url"
      | "deadline"
      | "cgpa"
      | "degree_programmes"
      | "departments"
      | "required_skills"
      | "batch_warning",
      string
    >
  > & { notes?: string[] };
  id: number;
  title: string;
  kind: string;
  company: string;
  location: string;
  status: string;
  deadline: string | null;
  source: string;
  apply_url: string | null;
  saved: boolean;
  applied: boolean;
  eligible: boolean | null;
  reasons: string[];
  eligibility_criteria: Record<string, string[] | number>;
};
type Data = {
  items: Job[];
  enabled: boolean;
  alerts: boolean;
  digest: boolean;
  history: { created_at: string; success: boolean; imported: number }[];
};
type Send = (action: string, id?: number, fields?: object) => void;
const due = (j: Job) =>
  j.deadline
    ? "Apply by " + new Date(j.deadline).toLocaleString()
    : deadlineLabels[j.deadline_type];

function review(event: FormEvent<HTMLFormElement>, job: Job, send: Send) {
  event.preventDefault();
  const fields = new FormData(event.currentTarget);
  const value = (name: string) => String(fields.get(name) ?? "").trim();
  const rules: Record<string, number | number[] | string[]> = {
    graduation_years: [2027],
  };
  for (const name of ["departments", "degree_programmes", "required_skills"]) {
    if (value(name))
      rules[name] = value(name)
        .split(",")
        .map((s) => s.trim());
  }
  if (value("cgpa")) rules.minimum_cgpa = Number(value("cgpa"));
  send("approve", job.id, {
    confirmed: true,
    title: value("title"),
    company: value("company"),
    kind: value("kind"),
    deadline_type: value("deadline_type"),
    deadline:
      value("deadline_type") === "FIXED"
        ? new Date(value("deadline")).toISOString()
        : null,
    location: value("location"),
    apply_url: value("url"),
    eligibility_criteria: rules,
  });
}

function localTime(value?: string | null) {
  if (!value) return "";
  const date = new Date(value);
  return new Date(date.getTime() - date.getTimezoneOffset() * 60000)
    .toISOString()
    .slice(0, 16);
}

function Verification({
  job,
  changed = false,
  children,
}: {
  job: Job;
  changed?: boolean;
  children?: React.ReactNode;
}) {
  const v = job.verification;
  const state = changed ? "unchecked" : (v?.state ?? "unchecked");
  return (
    <div className="radar-checks" aria-live="polite">
      <span
        data-tone={
          state === "active"
            ? "good"
            : ["closed", "missing", "mismatch"].includes(state)
              ? "bad"
              : "review"
        }
      >
        {changed ? "Edited link · verify manually" : linkLabels[state]}
      </span>
      {v?.expired && <span data-tone="bad">Deadline passed</span>}
      {v?.mismatch && <span data-tone="bad">Batch mismatch · 2027</span>}
      {!changed && v?.checked_at && (
        <small>Link checked {new Date(v.checked_at).toLocaleString()}</small>
      )}
      {children}
    </div>
  );
}

function Draft({ job, send }: { job: Job; send: Send }) {
  const s = job.suggestions ?? {};
  const [edits, setEdits] = useState<Record<string, string>>({});
  const [verified, setVerified] = useState("");
  const v = job.verification;
  const changed =
    edits.url !== undefined &&
    edits.url.trim().split(/[?#]/)[0] !== (s.url ?? "").split(/[?#]/)[0];
  const mode = field("deadline_type", job.deadline_type || "FIXED");
  const blocked = v?.blocked && (!changed || v.expired || v.mismatch);
  const version = JSON.stringify([s, edits, v]);
  function field(name: string, suggestion = "") {
    return {
      name,
      value: edits[name] ?? suggestion,
      onChange: (
        event: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>,
      ) => {
        setVerified("");
        setEdits({ ...edits, [name]: event.target.value });
      },
    };
  }
  return (
    <form onSubmit={(e) => review(e, job, send)}>
      <Verification job={job} changed={changed}>
        {blocked && (
          <strong>
            Approval blocked.{" "}
            {v?.expired || v?.mismatch
              ? "Reject this draft if it is ineligible for 2027."
              : "Provide a working employer link or reject this draft."}
          </strong>
        )}
      </Verification>
      {Object.keys(s).length > 0 && (
        <div className="radar-source">
          <strong>Suggested from the source</strong>
          <p>
            Check the details against the employer’s posting. Missing or
            uncertain fields need your review.
          </p>
          {s.batch_warning && <strong role="alert">{s.batch_warning}</strong>}
          {s.notes?.length && (
            <ul>
              {s.notes.map((note) => (
                <li key={note}>{note}</li>
              ))}
            </ul>
          )}
        </div>
      )}
      <div className="radar-fields">
        <label>
          Role
          <input required {...field("title", s.title || job.title)} />
        </label>
        <label>
          Employer
          <input required {...field("company", job.company || s.company)} />
        </label>
        <label>
          Location or remote
          <input required {...field("location", job.location || s.location)} />
        </label>
        <label>
          Type
          <select {...field("kind", s.kind || job.kind)}>
            <option value="JOB">Job</option>
            <option value="INTERNSHIP">Internship</option>
          </select>
        </label>
        <label>
          Employer registration URL
          <input
            type="url"
            required
            {...field("url", job.apply_url || s.url)}
          />
        </label>
        <label>
          Application deadline
          <select {...mode}>
            {Object.entries(deadlineLabels).map(([key, label]) => (
              <option
                key={key}
                value={key}
                disabled={Boolean(s.deadline) && key !== "FIXED"}
              >
                {label}
              </option>
            ))}
          </select>
        </label>
        {mode.value === "FIXED" ? (
          <label>
            Deadline in your time zone
            <input
              type="datetime-local"
              required
              {...field("deadline", localTime(job.deadline || s.deadline))}
            />
          </label>
        ) : (
          <p className="radar-source">
            {mode.value === "ROLLING"
              ? "Use only when the employer confirms rolling applications."
              : "Use when the employer lists no closing date."}{" "}
            Radar rechecks the link every six hours.
          </p>
        )}
        <label>
          Minimum CGPA
          <input
            type="number"
            min="0"
            max="10"
            step="0.01"
            {...field("cgpa", s.cgpa)}
          />
        </label>
        <label>
          Degree programmes
          <input
            {...field("degree_programmes", s.degree_programmes)}
            placeholder="BTech, BSc"
          />
        </label>
        <label>
          Departments
          <input
            {...field("departments", s.departments)}
            placeholder="CSE, IT"
          />
        </label>
        <label>
          Required skills
          <input
            {...field("required_skills", s.required_skills)}
            placeholder="Python, SQL"
          />
        </label>
      </div>
      <p>
        Separate values with commas. Leave a criterion blank only if the
        employer has no such requirement.
      </p>
      <label>
        <input
          type="checkbox"
          required
          disabled={blocked}
          checked={verified === version}
          onChange={(e) => setVerified(e.target.checked ? version : "")}
        />{" "}
        I verified the employer link, deadline information and all requirements
        for 2027 graduates.
      </label>
      <button disabled={blocked} className="student-primary-button">
        Approve and notify
      </button>
    </form>
  );
}

export default function RadarPage() {
  const { user } = useAuth();
  const ipc = user?.role === "IPC_ADMIN";
  const [data, setData] = useState<Data>();
  const [filter, setFilter] = useState("All");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    authenticatedRequest<Data>("/radar/")
      .then((d) => {
        if (active) setData(d);
      })
      .catch((e) => {
        if (active) setError(getApiErrorMessage(e));
      });
    return () => {
      active = false;
    };
  }, [user?.id]);
  async function send(action: string, id?: number, fields?: object) {
    setBusy(true);
    setError("");
    try {
      await authenticatedRequest(id ? "/radar/" + id + "/" : "/radar/", {
        method: "POST",
        body: JSON.stringify({ action, ...fields }),
      });
      setData(await authenticatedRequest<Data>("/radar/"));
    } catch (e) {
      setError(getApiErrorMessage(e));
    } finally {
      setBusy(false);
    }
  }
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 60000);
    return () => window.clearInterval(timer);
  }, []);
  const jobs = data?.items
    .filter(
      (j) =>
        ipc ||
        (j.deadline
          ? Date.parse(j.deadline) > now
          : ["ROLLING", "UNDISCLOSED"].includes(j.deadline_type)),
    )
    .filter(
      (j) =>
        filter === "All" ||
        (filter === "Saved" && j.saved) ||
        (filter === "Applied" && j.applied) ||
        (filter === "Matches" && j.eligible) ||
        (filter === "Internships" && j.kind === "INTERNSHIP") ||
        (filter === "Closing soon" &&
          j.deadline &&
          Date.parse(j.deadline) <= now + 172800000),
    );
  return (
    <main className="student-page radar">
      <header className="student-panel radar-head">
        <Radar size={36} />
        <div>
          <span className="student-eyebrow">OFF CAMPUS · CLASS OF 2027</span>
          <h1>Opportunity Radar</h1>
          <p>
            {ipc
              ? "Check the original posting and verify employer details before publishing."
              : "Discover off-campus roles reviewed by your placement office. Register directly with the employer."}
          </p>
          {!ipc && (
            <a
              href="https://offcampusjobs4u.com/2027-batch-off-campus-jobs/"
              target="_blank"
              rel="noopener noreferrer"
            >
              Browse all 2027 listings on OffCampusJobs4u ↗
            </a>
          )}
        </div>
      </header>
      {error && (
        <p role="alert" className="student-alert error">
          {error}
        </p>
      )}
      {!data && !error && <p role="status">Loading opportunities…</p>}
      {data && (
        <fieldset disabled={busy}>
          {ipc ? (
            <section className="student-panel">
              <h2>OffCampusJobs4u</h2>
              {data.enabled ? (
                <button
                  className="student-primary-button"
                  onClick={() => send("sync")}
                >
                  Sync now
                </button>
              ) : (
                <p>Live imports are paused by the administrator.</p>
              )}
              {data.history.map((h) => (
                <p key={h.created_at}>
                  {new Date(h.created_at).toLocaleString()} ·{" "}
                  {h.success ? h.imported + " new drafts" : "Sync failed"}
                </p>
              ))}
            </section>
          ) : (
            <section className="student-panel radar-actions">
              <label>
                Show{" "}
                <select
                  value={filter}
                  onChange={(e) => setFilter(e.target.value)}
                >
                  {[
                    "All",
                    "Matches",
                    "Internships",
                    "Closing soon",
                    "Saved",
                    "Applied",
                  ].map((f) => (
                    <option key={f}>{f}</option>
                  ))}
                </select>
              </label>
              <label>
                <input
                  type="checkbox"
                  checked={data.alerts}
                  onChange={(e) =>
                    send("preferences", undefined, { alerts: e.target.checked })
                  }
                />{" "}
                In-app alerts
              </label>
              <label>
                <input
                  type="checkbox"
                  checked={data.digest}
                  onChange={(e) =>
                    send("preferences", undefined, { digest: e.target.checked })
                  }
                />{" "}
                Daily email digest
              </label>
            </section>
          )}
          {!ipc && !data.enabled && (
            <p>
              Automatic imports are paused. Only reviewed listings appear here.
            </p>
          )}
          {!jobs?.length && (
            <div className="student-panel">
              <h2>
                {ipc ? "No listings to review" : "No openings in this view"}
              </h2>
              <p>
                {ipc
                  ? "Imported drafts will appear here."
                  : "Matches depend on your verified 2027 academic profile and available openings."}
              </p>
            </div>
          )}
          {jobs?.map((j) => (
            <article className="student-panel" key={j.id}>
              <span className="student-eyebrow">
                {j.kind} ·{" "}
                {ipc
                  ? j.status
                  : j.applied
                    ? "Applied"
                    : j.eligible
                      ? "Eligible"
                      : "Profile verification needed"}
              </span>
              <h2>{j.title}</h2>
              {j.company && (
                <p>
                  {j.company} · {j.location} · {due(j)}
                </p>
              )}
              <a href={j.source} target="_blank" rel="noopener noreferrer">
                Source · OffCampusJobs4u ↗
              </a>
              {ipc && j.status !== "PENDING" && j.verification && (
                <Verification job={j}>
                  {["CLOSED", "REVIEW", "ARCHIVED"].includes(j.status) && (
                    <strong>Hidden from students</strong>
                  )}
                </Verification>
              )}
              {ipc && j.status === "PENDING" && <Draft job={j} send={send} />}
              {ipc && ["PENDING", "PUBLISHED"].includes(j.status) && (
                <button
                  className="student-secondary-button"
                  onClick={() => send("reject", j.id)}
                >
                  {j.status === "PENDING" ? "Reject" : "Withdraw"}
                </button>
              )}
              {!ipc && (
                <>
                  <p>{j.reasons.join(" ")}</p>
                  <p>
                    {Object.entries(j.eligibility_criteria)
                      .map(
                        ([key, v]) =>
                          key.replaceAll("_", " ") +
                          " · " +
                          (Array.isArray(v) ? v.join(", ") : v),
                      )
                      .join("  /  ")}
                  </p>
                  {j.eligible && j.apply_url && (
                    <div className="radar-actions">
                      <a
                        className="student-primary-button"
                        href={j.apply_url}
                        target="_blank"
                        rel="noopener noreferrer"
                      >
                        Register at {new URL(j.apply_url).hostname}{" "}
                        <ArrowUpRight size={16} />
                      </a>
                      <button
                        className="student-secondary-button"
                        onClick={() => send(j.saved ? "unsave" : "save", j.id)}
                      >
                        {j.saved ? "Unsave" : "Save"}
                      </button>
                      {!j.applied && (
                        <button
                          className="student-secondary-button"
                          onClick={() => send("applied", j.id)}
                        >
                          Mark as applied
                        </button>
                      )}
                    </div>
                  )}
                </>
              )}
            </article>
          ))}
        </fieldset>
      )}
    </main>
  );
}
