import { useState } from "react";
import { Link } from "react-router-dom";

import ThemeToggle from "../components/ThemeToggle";
import { useAuth } from "../context/AuthContext";
import { getApiErrorMessage, resendStudentVerification } from "../services/auth";
import "./StudentPages.css";

export default function SettingsPage() {
  const { user, isLoading, reloadUser } = useAuth();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  async function resend() {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const response = await resendStudentVerification();
      setNotice(response.detail);
      await reloadUser();
    } catch (requestError) {
      setError(getApiErrorMessage(requestError));
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="student-page">
      <h1>Settings</h1>
      <section className="student-panel">
        <h2>Appearance</h2>
        <ThemeToggle />
      </section>
      <section className="student-panel">
        <h2>Account</h2>
        {isLoading ? <p>Loading account…</p> : user ? (
          <>
            <p>{user.username} · {user.email}</p>
            {user.role === "STUDENT" && (
              <>
                <p>University email {user.is_verified ? "verified" : "awaiting verification"}.</p>
                {!user.is_verified && <button className="student-secondary-button" type="button" disabled={busy} onClick={() => void resend()}>Send verification email</button>}
              </>
            )}
            <p><Link to="/forgot-password">Request a password reset</Link></p>
          </>
        ) : <Link to="/login">Sign in to manage your account</Link>}
        {notice && <p role="status">{notice}</p>}
        {error && <p className="student-alert error" role="alert">{error}</p>}
      </section>
    </main>
  );
}
