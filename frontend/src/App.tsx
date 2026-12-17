import { RouterProvider, createBrowserRouter } from "react-router-dom";

import Layout from "./Layout";
import Home from "./Home";
import { opportunityRoutes } from "./features/opportunities/routes";
import LoginPage from "./pages/LoginPage";
import ForgotPasswordPage from "./pages/ForgotPasswordPage";
import ResetPasswordPage from "./pages/ResetPasswordPage";
import RegisterPage from "./pages/RegisterPage";
import RecruiterDashboardPage from "./pages/RecruiterDashboardPage";
import IpcDashboardPage from "./pages/IpcDashboardPage";
import ApplicationsPage from "./pages/ApplicationsPage";
import StudentProfilePage from "./pages/StudentProfilePage";
import NotificationsPage from "./pages/NotificationsPage";
import AlumniDashboardPage from "./pages/AlumniDashboardPage";
import AlumniProfilePage from "./pages/AlumniProfilePage";
import AlumniReferralsPage from "./pages/AlumniReferralsPage";
import AlumniNetworkPage from "./pages/AlumniNetworkPage";
import StudentReferralRequestsPage from "./pages/StudentReferralRequestsPage";
import RequireRole from "./components/RequireRole";
import RecruiterApplicationsPage from "./pages/RecruiterApplicationsPage";
import SavedOpportunitiesPage from "./pages/SavedOpportunitiesPage";
import SettingsPage from "./pages/SettingsPage";
import VerifyEmailPage from "./pages/VerifyEmailPage";

import RadarPage from "./pages/RadarPage";

const router = createBrowserRouter([
  {
    element: <Layout />,
    children: [
      { path: "/", element: <Home /> },
      { path: "/login", element: <LoginPage /> },
      { path: "/login/:role", element: <LoginPage /> },
      { path: "/forgot-password", element: <ForgotPasswordPage /> },
      { path: "/reset-password", element: <ResetPasswordPage /> },
      { path: "/verify-email", element: <VerifyEmailPage /> },
      { path: "/register", element: <RegisterPage /> },
      { path: "/register/:role", element: <RegisterPage /> },
      ...opportunityRoutes,
      { path: "/radar", element: <RequireRole allowedRoles={["STUDENT", "IPC_ADMIN"]}><RadarPage /></RequireRole> },
      {
        path: "/recruiter",
        element: <RequireRole allowedRoles={["RECRUITER"]}><RecruiterDashboardPage /></RequireRole>,
      },
      {
        path: "/recruiter/applications",
        element: <RequireRole allowedRoles={["RECRUITER"]}><RecruiterApplicationsPage /></RequireRole>,
      },
      {
        path: "/ipc",
        element: <RequireRole allowedRoles={["IPC_ADMIN"]}><IpcDashboardPage /></RequireRole>,
      },
      { path: "/saved", element: <SavedOpportunitiesPage /> },
      { path: "/applications", element: <ApplicationsPage /> },
      { path: "/notifications", element: <NotificationsPage /> },
      {
        path: "/alumni",
        element: <RequireRole allowedRoles={["ALUMNI"]}><AlumniDashboardPage /></RequireRole>,
      },
      {
        path: "/alumni/profile",
        element: <RequireRole allowedRoles={["ALUMNI"]}><AlumniProfilePage /></RequireRole>,
      },
      {
        path: "/alumni/referrals",
        element: <RequireRole allowedRoles={["ALUMNI"]}><AlumniReferralsPage /></RequireRole>,
      },
      {
        path: "/alumni/network",
        element: <RequireRole allowedRoles={["STUDENT"]}><AlumniNetworkPage /></RequireRole>,
      },
      {
        path: "/referrals",
        element: <RequireRole allowedRoles={["STUDENT"]}><StudentReferralRequestsPage /></RequireRole>,
      },
      { path: "/profile", element: <StudentProfilePage /> },
      { path: "/settings", element: <SettingsPage /> },
    ],
  },
]);

export default function App() {
  return <RouterProvider router={router} />;
}
