import { useEffect, useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import {
  ArrowUpRight,
  Bell,
  Bookmark,
  BriefcaseBusiness,
  Building2,
  ClipboardCheck,
  FileText,
  GraduationCap,
  LayoutGrid,
  LogOut,
  Menu,
  Radar,
  Send,
  Settings,
  UserRound,
  UsersRound,
  X,
  type LucideIcon,
} from "lucide-react";
import { useAuth } from "./context/AuthContext";
import ThemeToggle from "./components/ThemeToggle";
import "./Layout.css";

type Entry = [string, string, LucideIcon];
const jobs: Entry = ["/opportunities", "Opportunities", BriefcaseBusiness];
const notices: Entry = ["/notifications", "Notifications", Bell];
const radar: Entry = ["/radar", "Opportunity Radar", Radar];
const menus: Record<string, Entry[]> = {
  STUDENT: [
    radar,
    jobs,
    ["/applications", "Applications", FileText],
    ["/alumni/network", "Alumni network", UsersRound],
    ["/referrals", "My referrals", Send],
    notices,
    ["/profile", "My profile", UserRound],
  ],
  ALUMNI: [
    ["/alumni", "Alumni dashboard", GraduationCap],
    ["/alumni/referrals", "Referral requests", Send],
    ["/alumni/profile", "Professional profile", UserRound],
    notices,
  ],
  RECRUITER: [
    ["/recruiter", "Recruiter workspace", Building2],
    ["/recruiter/applications", "Applicants", UsersRound],
    jobs,
  ],
  IPC_ADMIN: [["/ipc", "Approval queues", ClipboardCheck], radar, jobs],
  SYSTEM_ADMIN: [jobs],
};
const roleLabels: Record<string, string> = {
  STUDENT: "Student",
  RECRUITER: "Recruiter",
  ALUMNI: "Alumni",
  IPC_ADMIN: "Placement office",
  SYSTEM_ADMIN: "System admin",
};

function Brand() {
  return (
    <NavLink className="brand" to="/" aria-label="Nexus Career home">
      <img src="/mark.svg" alt="" width="36" height="36" />
      Nexus Career
    </NavLink>
  );
}

function Navigation() {
  const { user, logout, isLoading } = useAuth();
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const links: Entry[] = [
    ["/", "Overview", LayoutGrid],
    ...(user ? (menus[user.role] ?? [jobs]) : [jobs]),
    ["/saved", "Saved opportunities", Bookmark],
    ["/settings", "Settings", Settings],
  ];
  const current =
    links.find(([to]) => to === pathname)?.[1] ??
    (pathname.startsWith("/opportunities/") ? "Opportunity details" : "Workspace");
  const signOut = async () => {
    await logout();
    navigate("/login", { replace: true });
  };
  return (
    <header
      className={user ? "member-bar" : "guest-bar"}
      onKeyDown={(e) => {
        if (e.key === "Escape") setOpen(false);
      }}
    >
      <div className="bar-inner">
        <Brand />
        {user && <span className="area">{current}</span>}
        <div className="tools">
          <ThemeToggle />
          {user ? (
            <>
              {links.includes(notices) && (
                <NavLink className="tool" to="/notifications" aria-label="Notifications">
                  <Bell size={19} />
                </NavLink>
              )}
              <NavLink className="identity" to="/settings" aria-label="Account settings">
                <span>{user.username.slice(0, 2).toUpperCase()}</span>
                <div>
                  {user.username}
                  <small>{roleLabels[user.role]}</small>
                </div>
              </NavLink>
              <button
                type="button"
                className="tool"
                title="Sign out"
                aria-label="Sign out"
                onClick={() => void signOut()}
              >
                <LogOut size={18} />
              </button>
            </>
          ) : (
            !isLoading && (
              <>
                <NavLink className="login-link" to="/login">
                  Sign in
                </NavLink>
                <NavLink className="primary join" to="/register">
                  Get started <ArrowUpRight size={17} />
                </NavLink>
              </>
            )
          )}
          <button
            className="tool nav-trigger"
            type="button"
            aria-controls="workspace-nav"
            aria-expanded={open}
            aria-label={open ? "Close navigation" : "Open navigation"}
            onClick={() => setOpen(!open)}
          >
            {open ? <X size={21} /> : <Menu size={21} />}
          </button>
        </div>
        <nav
          id="workspace-nav"
          className={open ? "nav-links expanded" : "nav-links"}
          aria-label="Main navigation"
          aria-busy={isLoading}
        >
          {user && <small>{roleLabels[user.role]} workspace</small>}
          {links.map(([to, label, Icon]) => (
            <NavLink key={to} to={to} end={to !== "/opportunities"} onClick={() => setOpen(false)}>
              <Icon size={18} />
              {label}
            </NavLink>
          ))}
          {!user && (
            <NavLink className="mobile-register" to="/register">
              Create account
            </NavLink>
          )}
        </nav>
      </div>
    </header>
  );
}

export default function Layout() {
  const { user } = useAuth();
  const { pathname } = useLocation();
  useEffect(() => {
    if (!window.location.hash) window.scrollTo(0, 0);
  }, [pathname]);
  const auth = /^\/(login|register|forgot-password|reset-password)(\/|$)/.test(pathname);
  if (auth)
    return (
      <div className="auth-shell">
        <Outlet />
      </div>
    );
  return (
    <div className={user ? "member-shell" : "guest-shell"}>
      <Navigation key={pathname} />
      <div className="app-main">
        <Outlet />
      </div>
    </div>
  );
}
