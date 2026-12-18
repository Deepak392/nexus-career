import { useState } from "react";
import { Link } from "react-router-dom";

import { useAuth } from "../context/AuthContext";
import PageControls from "../components/PageControls";
import { usePagedRequest } from "../hooks/usePagedRequest";
import { getApiErrorMessage } from "../services/auth";
import {
  getNotifications,
  markNotificationRead,
  type InAppNotification,
} from "../services/student";
import "./StudentPages.css";

function formatDate(value: string) {
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(value));
}

export default function NotificationsPage() {
  const { user } = useAuth();
  const [updating, setUpdating] = useState<number | null>(null);
  const [actionError, setActionError] = useState("");
  const ownerId = user?.id;
  const { data, page, setPage, error, loading, reload } = usePagedRequest(ownerId !== undefined ? getNotifications : null, ownerId);
  const notifications = data?.results ?? [];

  async function handleMarkRead(notification: InAppNotification) {
    if (notification.read_at) return;
    setUpdating(notification.id);
    setActionError("");
    try {
      await markNotificationRead(notification.id);
      reload();
    } catch (requestError) {
      setActionError(getApiErrorMessage(requestError));
    } finally {
      setUpdating(null);
    }
  }

  if (!user) {
    return (
      <main className="student-page">
        <h1>Notifications</h1>
        <p>Sign in to view your notifications.</p>
        <Link to="/login">Sign in</Link>
      </main>
    );
  }

  const unreadCount = data?.unread_count;

  return (
    <main className="student-page">
      <header className="student-page-header">
        <div>
          <p className="student-eyebrow">NEXUS CAREER</p>
          <h1>Notifications</h1>
          <p className="student-muted">
            {unreadCount === undefined ? "" : unreadCount === 0 ? "You're all caught up." : unreadCount + " unread notification(s)"}
          </p>
        </div>
        <button className="student-secondary-button" type="button" onClick={() => { setActionError(""); reload(); }}>
          Refresh
        </button>
      </header>
      {(error || actionError) && <div className="student-alert error" role="alert">{error || actionError}</div>}
      {loading ? (
        <div className="student-panel student-state">Loading notifications…</div>
      ) : error ? null : notifications.length === 0 ? (
        <section className="student-panel student-empty">
          <h2>No notifications yet</h2>
          <p>Updates about your applications will appear here.</p>
          <Link className="student-primary-button" to="/opportunities">Browse opportunities</Link>
        </section>
      ) : (
        <div className="student-application-list">
          {notifications.map((notification) => (
            <article
              className={"student-panel student-notification-card" + (notification.read_at ? "" : " unread")}
              key={notification.id}
            >
              <div className="student-application-heading">
                <div>
                  <h2>{notification.title}</h2>
                  <p className="student-muted">{notification.message}</p>
                  <time className="student-muted">{formatDate(notification.created_at)}</time>
                </div>
                {!notification.read_at && <span className="student-status">Unread</span>}
              </div>
              <div className="student-actions">
                {notification.notification_type === "RADAR" && <Link to="/radar">Open Opportunity Radar</Link>}
                {notification.application_id && (
                  <Link to="/applications">View my application</Link>
                )}
                {notification.referral_request_id && (
                  <Link to={user.role === "ALUMNI" ? "/alumni/referrals" : "/referrals"}>
                    View referral request
                  </Link>
                )}
                {!notification.read_at && (
                  <button
                    className="student-secondary-button"
                    type="button"
                    disabled={updating !== null}
                    onClick={() => void handleMarkRead(notification)}
                  >
                    {updating === notification.id ? "Updating…" : "Mark as read"}
                  </button>
                )}
              </div>
            </article>
          ))}
        </div>
      )}
      <PageControls label="Notification pages" page={page} previous={Boolean(data?.previous)} next={Boolean(data?.next)} disabled={loading || updating !== null} onChange={setPage} />
    </main>
  );
}
