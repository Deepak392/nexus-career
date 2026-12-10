import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { useAuth } from "../context/AuthContext";
import { getOpportunityById, getSavedIds, importBrowserSaves, toggleSaved } from "../features/opportunities/api";
import { getApiErrorMessage } from "../services/auth";
import type { Opportunity } from "../types";
import PageControls from "../components/PageControls";
import "./StudentPages.css";

const pageSize = 12;

type SavedItem = { id: string; opportunity: Opportunity | null; failed: boolean };

function SavedList({ userId }: { userId?: number }) {
  const [ids, setIds] = useState(() => getSavedIds(userId));
  const [page, setPage] = useState(1);
  const [items, setItems] = useState<SavedItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [retry, setRetry] = useState(0);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    const pageIds = ids.slice((page - 1) * pageSize, page * pageSize);
    Promise.all(pageIds.map(async (id): Promise<SavedItem> => {
      try {
        return { id, opportunity: await getOpportunityById(id), failed: false };
      } catch {
        return { id, opportunity: null, failed: true };
      }
    })).then((results) => {
      if (active) {
        setItems(results);
        setLoading(false);
      }
    });
    return () => { active = false; };
  }, [ids, page, retry]);

  function remove(id: string) {
    try {
      if (getSavedIds(userId).includes(id)) toggleSaved(id, userId);
      const nextIds = getSavedIds(userId);
      setIds(nextIds);
      setLoading(true);
      setPage(Math.min(page, Math.max(1, Math.ceil(nextIds.length / pageSize))));
      setError("");
    } catch (requestError) {
      setError(getApiErrorMessage(requestError));
    }
  }

  function importSaves() {
    if (userId === undefined) return;
    try {
      setIds(importBrowserSaves(userId));
      setPage(1);
      setLoading(true);
      setError("");
    } catch (requestError) {
      setError(getApiErrorMessage(requestError));
    }
  }

  return (
    <main className="student-page">
      <header className="student-page-header">
        <div><h1>Saved opportunities</h1><p>Saved in this browser.</p></div>
        <Link className="student-secondary-button" to="/opportunities">Browse opportunities</Link>
      </header>
      {userId !== undefined && getSavedIds().some((id) => !ids.includes(id)) && (
        <button className="student-secondary-button" type="button" onClick={importSaves}>Import saves from this browser</button>
      )}
      {error && <p className="student-alert error" role="alert">{error}</p>}
      {loading ? <p role="status">Loading saved opportunities…</p> : ids.length === 0 ? (
        <p className="student-panel">Your saved opportunities will appear here.</p>
      ) : (
        <div className="student-application-list">
          {items.map(({ id, opportunity, failed }) => (
            <article className="student-panel" key={id}>
              {opportunity ? <>
                <h2><Link to={`/opportunities/${id}`}>{opportunity.title}</Link></h2>
                <p>{opportunity.company} · {opportunity.location}</p>
              </> : <p>{failed ? "Could not load this opportunity." : "This opportunity is no longer available."}</p>}
              {failed && <button type="button" className="student-secondary-button" onClick={() => { setLoading(true); setRetry(retry + 1); }}>Try again</button>}
              <button type="button" className="student-secondary-button" onClick={() => remove(id)}>Remove from saved</button>
            </article>
          ))}
        </div>
      )}
      <PageControls label="Saved opportunities pages" page={page} previous={page > 1} next={page * pageSize < ids.length} disabled={loading} onChange={(nextPage) => { setLoading(true); setPage(nextPage); }} />
    </main>
  );
}

export default function SavedOpportunitiesPage() {
  const { user, isLoading } = useAuth();
  return isLoading ? <p role="status">Loading saved opportunities…</p> : <SavedList key={user?.id ?? "guest"} userId={user?.id} />;
}
