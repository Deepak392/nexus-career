import { ArrowRight, CalendarDays, MapPin } from "lucide-react";
import { Link } from "react-router-dom";
import type { Opportunity } from "../../../types";
import { formatDate } from "../../../utils/format";

export default function OpportunityCard({ opportunity: o }: { opportunity: Opportunity }) {
  return (
    <article className="card listing">
      <div className="row">
        <span className="company-mark" aria-hidden="true">
          {o.company.slice(0, 2).toUpperCase()}
        </span>
        <span className="badge">{o.type}</span>
        {o.source === "External" && <span className="badge ext">External</span>}
      </div>
      <p className="company">{o.company}</p>
      <h3>{o.title}</h3>
      <p className="muted">
        <MapPin size={15} />
        {[...new Set([o.location, o.mode])].filter(Boolean).join(" · ")}
      </p>
      {o.compensation !== "Not specified" && (
        <p className="muted">Compensation {Number(o.compensation).toLocaleString("en-IN")}</p>
      )}
      <div className="chips">
        {o.skills.slice(0, 3).map((s) => (
          <span key={s} className="chip">
            {s}
          </span>
        ))}
      </div>
      <p className="muted deadline">
        <CalendarDays size={15} />
        Apply by {formatDate(o.deadline)}
      </p>
      <Link className="btn" to={`/opportunities/${o.id}`} state={{ fromOpportunityNavigation: true }}>
        View details <ArrowRight size={16} />
      </Link>
    </article>
  );
}
