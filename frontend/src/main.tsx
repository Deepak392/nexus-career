import "@fontsource-variable/inter/index.css";
import "@fontsource-variable/plus-jakarta-sans/index.css";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import "./index.css";
import "./design-system.css";
import "./features/opportunities/pages/Eligibility.css";
import App from "./App";
import { AuthProvider } from "./context/AuthContext";
import ThemeProvider from "./context/ThemeProvider";

import "./workspaces.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <ThemeProvider>
      <AuthProvider>
        <App />
      </AuthProvider>
    </ThemeProvider>
  </StrictMode>
);
