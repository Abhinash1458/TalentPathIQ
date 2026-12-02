import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App";
import DemoStudentSwitcher from "./DemoStudentSwitcher";
import { installDemoStudentFetch } from "./utils/demoStudent";
import "./index.css";

// Dev/QA demo student switch: must run before any component fetches.
installDemoStudentFetch();

const API_BASE_URL = `${(import.meta.env.VITE_API_BASE_URL || "").replace(/\/$/, "")}/api`;

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <App />
    <DemoStudentSwitcher apiBaseUrl={API_BASE_URL} />
  </React.StrictMode>
);
