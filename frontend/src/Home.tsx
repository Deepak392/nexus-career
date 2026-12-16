import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  ArrowRight,
  ArrowUpRight,
  Bell,
  Bookmark,
  BriefcaseBusiness,
  Building2,
  CalendarDays,
  FileText,
  GraduationCap,
  Search,
  Send,
  UsersRound,
  type LucideIcon,
} from "lucide-react";

import { useAuth } from "./context/AuthContext";
import { getOpportunities, getSavedIds } from "./features/opportunities/api";
import { getStudentApplications, getNotifications } from "./services/student";
import { getAlumniMetrics, getPendingAlumniVerifications } from "./services/alumni";
import {
  getPendingCompanies,
  getPendingOpportunities,
  getRecruiterApplications,
  getRecruiterOpportunities,
} from "./services/workflow";
import { dayPart, welcomeName } from "./utils/welcome";
import { formatDate } from "./utils/format";
import type { Opportunity } from "./types";
import "./Home.css";

const audiences = [
  {
    role: "student",
    title: "Students",
    icon: GraduationCap,
    copy: "Find jobs and internships, check your eligibility and track applications.",
    action: "Join as a student",
  },
  {
    role: "alumni",
    title: "Alumni",
    icon: UsersRound,
    copy: "Reconnect with your campus and help students through professional referrals.",
    action: "Join as alumni",
  },
  {
    role: "recruiter",
    title: "Recruiters",
    icon: BriefcaseBusiness,
    copy: "Publish openings, review candidates and build your campus hiring pipeline.",
    action: "Join as a recruiter",
  },
];

function PublicHome() {
  const navigate = useNavigate();
  function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const term = String(new FormData(event.currentTarget).get("query")).trim();
    navigate(term ? "/opportunities?q=" + encodeURIComponent(term) : "/opportunities");
  }
  return (
    <main className="landing">
      <section className="hero">
        <div className="wrap">
          <div className="hero-copy">
            <div className="eyebrow">Campus career network</div>
            <h1>
              Your campus.
              <br />
              <em>Your next move.</em>
            </h1>
            <p>
              Discover jobs and internships, connect with alumni and recruit talent from your university
              community.
            </p>
            <form className="role-search" onSubmit={search} role="search">
              <Search size={21} aria-hidden="true" />
              <input
                type="search"
                name="query"
                aria-label="Search opportunities"
                placeholder="Search roles or skills"
              />
              <button className="primary" type="submit">
                Search <ArrowRight size={17} />
              </button>
            </form>
            <div className="explore">
              <span>Explore</span>
              <Link to="/opportunities?type=Internship">Internships</Link>
              <Link to="/opportunities?type=Job">Jobs</Link>
              <Link to="/opportunities?mode=Remote">Remote</Link>
            </div>
          </div>
        </div>
      </section>
      <section className="wrap audience">
        <div className="section-title">
          <h2>Choose your workspace</h2>
          <Link to="/login">
            Sign in <ArrowRight size={16} />
          </Link>
        </div>
        <div className="tiles">
          {audiences.map(({ role, title, icon: Icon, copy, action }) => (
            <Link className="tile" key={role} to={"/register/" + role}>
              <span className="tile-icon">
                <Icon size={24} />
              </span>
              <h3>{title}</h3>
              <p>{copy}</p>
              <strong>
                {action}
                <ArrowRight size={16} />
              </strong>
            </Link>
          ))}
        </div>
        <Listings />
      </section>
    </main>
  );
}

function Listings() {
  const [jobs, setJobs] = useState<Opportunity[]>();
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let active = true;
    getOpportunities({ limit: 4, sort: "newest" })
      .then((page) => {
        if (active) setJobs(page.items.slice(0, 4));
      })
      .catch(() => {
        if (active) setFailed(true);
      });
    return () => {
      active = false;
    };
  }, []);
  return (
    <section className="latest">
      <div className="section-title">
        <h2>Latest opportunities</h2>
        <Link to="/opportunities">
          View all <ArrowRight size={16} />
        </Link>
      </div>
      <div className="listing-list">
        {jobs?.length ? (
          jobs.map((job) => (
            <Link key={job.id} to={"/opportunities/" + job.id}>
              <span className="company-mark">{job.company.slice(0, 2).toUpperCase()}</span>
              <div>
                <h3>{job.title}</h3>
                <span>
                  {[job.company, job.location, job.mode]
                    .filter((v, i, a) => v && a.indexOf(v) === i)
                    .join(" · ")}
                </span>
              </div>
              <span className="badge">{job.type}</span>
              <span className="date">Apply by {formatDate(job.deadline)}</span>
              <ArrowUpRight size={18} />
            </Link>
          ))
        ) : (
          <p role="status">
            {failed
              ? "We couldn’t load the latest roles. Open all opportunities to try again."
              : jobs
                ? "No openings are published yet."
                : "Loading opportunities…"}
          </p>
        )}
      </div>
    </section>
  );
}

type Metric = [string, string, LucideIcon, () => Promise<number>];
const totalJobs = async () => (await getOpportunities({ limit: 1 })).total;
const published: Metric = ["Open opportunities", "/opportunities", BriefcaseBusiness, totalJobs];
const unread: Metric = [
  "Unread notifications",
  "/notifications",
  Bell,
  async () => (await getNotifications()).unread_count,
];
function workspace(
  role: string,
  id: number,
): { intro: string; action: string; to: string; metrics: Metric[] } {
  const saved: Metric = ["Saved opportunities", "/saved", Bookmark, async () => getSavedIds(id).length];
  switch (role) {
    case "STUDENT":
      return {
        intro: "Track your applications and discover new roles on campus.",
        action: "Explore opportunities",
        to: "/opportunities",
        metrics: [
          [
            "My applications",
            "/applications",
            FileText,
            async () => (await getStudentApplications()).count,
          ],
          saved,
          unread,
        ],
      };
    case "RECRUITER":
      return {
        intro: "Manage your openings and follow candidates through each hiring stage.",
        action: "Open recruiter workspace",
        to: "/recruiter",
        metrics: [
          [
            "Your listings",
            "/recruiter",
            BriefcaseBusiness,
            async () => (await getRecruiterOpportunities()).count,
          ],
          [
            "Applicants",
            "/recruiter/applications",
            UsersRound,
            async () => (await getRecruiterApplications()).count,
          ],
          saved,
        ],
      };
    case "ALUMNI":
      return {
        intro: "Review student requests and keep your professional profile current.",
        action: "Review referral requests",
        to: "/alumni/referrals",
        metrics: [
          [
            "Pending referrals",
            "/alumni/referrals",
            Send,
            async () => (await getAlumniMetrics()).pending,
          ],
          unread,
          saved,
        ],
      };
    case "IPC_ADMIN":
      return {
        intro: "Check the queues for companies, alumni and opportunities awaiting review.",
        action: "Review approvals",
        to: "/ipc",
        metrics: [
          [
            "Pending companies",
            "/ipc#companies",
            Building2,
            async () => (await getPendingCompanies()).count,
          ],
          [
            "Pending alumni",
            "/ipc#alumni",
            GraduationCap,
            async () => (await getPendingAlumniVerifications()).count,
          ],
          [
            "Pending listings",
            "/ipc#openings",
            BriefcaseBusiness,
            async () => (await getPendingOpportunities()).count,
          ],
        ],
      };
    default:
      return {
        intro: "Review the public catalogue and manage your workspace preferences.",
        action: "Account settings",
        to: "/settings",
        metrics: [published, saved],
      };
  }
}

function Workspace({ role, id, username }: { role: string; id: number; username: string }) {
  const [now, setNow] = useState(() => new Date());
  const [values, setValues] = useState<Record<string, number | null>>({});
  const { intro, action, to, metrics } = workspace(role, id);
  useEffect(() => {
    const update = () => setNow(new Date());
    const timer = window.setInterval(update, 60000);
    window.addEventListener("focus", update);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener("focus", update);
    };
  }, []);
  useEffect(() => {
    let active = true;
    for (const [label, , , load] of workspace(role, id).metrics) {
      load()
        .catch(() => null)
        .then((value) => {
          if (active) setValues((current) => ({ ...current, [label]: value }));
        });
    }
    return () => {
      active = false;
    };
  }, [role, id]);
  const name = welcomeName(username);
  const period = dayPart(now.getHours());
  return (
    <main className="workspace">
      <section className={"hero greeting " + period}>
        <div className="hero-copy">
          <div className="today">
            <CalendarDays size={16} />
            {now.toLocaleDateString(undefined, { weekday: "long", month: "long", day: "numeric" })}
          </div>
          <h1>
            Good {period}
            {name ? ", " + name : ""}.
          </h1>
          <p>{intro}</p>
          <Link to={to} className="primary">
            {action}
            <ArrowRight size={17} />
          </Link>
        </div>
      </section>
      <section className="tiles metrics" aria-label="Workspace summary">
        {metrics.map(([label, url, Icon]) => (
          <Link key={label} to={url} className="tile">
            <span className="tile-icon">
              <Icon size={22} />
            </span>
            <div>
              <h3>{label}</h3>
              <strong>{values[label] === null ? "Unavailable" : (values[label] ?? "…")}</strong>
            </div>
            <ArrowUpRight size={17} />
          </Link>
        ))}
      </section>
      <Listings />
    </main>
  );
}

export default function Home() {
  const { user, isLoading } = useAuth();
  if (isLoading)
    return (
      <main className="wrap" role="status">
        Loading workspace…
      </main>
    );
  return user ? <Workspace key={user.id} {...user} /> : <PublicHome />;
}
