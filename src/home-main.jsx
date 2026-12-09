import React from "react";
import { createRoot } from "react-dom/client";
import Home from "./pages/home/Home.jsx";

createRoot(document.getElementById("home-root")).render(
  <React.StrictMode>
    <Home />
  </React.StrictMode>
);