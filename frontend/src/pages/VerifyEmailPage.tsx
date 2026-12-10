import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { useAuth } from "../context/AuthContext";
import { confirmStudentEmail, getApiErrorMessage } from "../services/auth";
import "./StudentPages.css";

export default function VerifyEmailPage() {
  const [params] = useSearchParams();
  const { user, reloadUser } = useAuth();
  const [pending, setPending] = useState(false);
  const [verified, setVerified] = useState(false);
  const [error, setError] = useState("");
  const uid = params.get("uid");
  const token = params.get("token");

  async function verify() {
    if (!uid || !token) return;
    setPending(true);
    setError("");
    try {
      await confirmStudentEmail(uid, token);
      setVerified(true);
      if (user) await reloadUser();
    } catch (requestError) {
      setError(getApiErrorMessage(requestError));
    } finally {
      setPending(false);
    }
  }

  return (
    <main className="student-page">
      <div className="student-panel">
        <h1>Verify your university email</h1>
        {error && <p className="student-alert error" role="alert">{error}</p>}
        {verified ? (
          <p role="status">Email verified. <Link to={user?.role === "STUDENT" ? "/profile" : "/login/student"}>Continue to your account</Link>.</p>
        ) : uid && token ? (
          <button className="student-primary-button" type="button" disabled={pending} onClick={() => void verify()}>
            {pending ? "Verifying…" : "Confirm email"}
          </button>
        ) : <p>This verification link is incomplete.</p>}
        {!verified && <p><Link to="/settings">Go to account settings to request a new link</Link>.</p>}
      </div>
    </main>
  );
}
