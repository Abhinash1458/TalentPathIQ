
import React, { useState } from "react";

import {
  BookOpen,
  ChartNoAxesCombined,
  GraduationCap,
  Eye,
  EyeOff,
} from "lucide-react";

import logo from "../../assets/talentpath-logo.png";
import "./Home.css";

const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || ""
).replace(/\/$/, "");

// =================================
// PLATFORM FEATURES
// =================================

const features = [
  {
    id: 1,
    icon: BookOpen,
    title: "Structured learning",
    description:
      "Explore industry-relevant courses with structured modules and practical lessons.",
  },
  {
    id: 2,
    icon: ChartNoAxesCombined,
    title: "Track your progress",
    description:
      "Monitor your learning progress, assignment submissions and quiz performance.",
  },
  {
    id: 3,
    icon: GraduationCap,
    title: "Career-ready skills",
    description:
      "Build technical expertise and prepare for real-world challenges.",
  },
];

export default function Home() {
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);

  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [loading, setLoading] = useState(false);

  // =================================
  // LOGIN FUNCTION
  // =================================

  const handleLogin = async (e) => {
    e.preventDefault();

    if (loading) return;

    setError("");
    setSuccess("");

    if (!identifier.trim() || !password) {
      setError(
        "Please enter your username/email and password."
      );
      return;
    }

    setLoading(true);

    try {
      // STEP 1: GET CSRF TOKEN

      const csrfResponse = await fetch(
        `${API_BASE_URL}/api/csrf/`,
        {
          method: "GET",
          credentials: "include",
        }
      );

      if (!csrfResponse.ok) {
        throw new Error("Unable to obtain CSRF token.");
      }

      const csrfData = await csrfResponse.json();

      // STEP 2: LOGIN REQUEST

      const response = await fetch(
        `${API_BASE_URL}/api/login/`,
        {
          method: "POST",
          credentials: "include",

          headers: {
            "Content-Type": "application/json",
            "X-CSRFToken": csrfData.csrfToken,
          },

          body: JSON.stringify({
            identifier: identifier.trim(),
            password: password,
          }),
        }
      );

      const data = await response.json();

      // STEP 3: HANDLE INVALID LOGIN

      if (!response.ok || !data.success) {
        setError(
          data.detail ||
          data.message ||
          data.error ||
          "Invalid username/email or password."
        );

        return;
      }

      // STEP 4: VERIFY AUTHENTICATED SESSION

      const userResponse = await fetch(
        `${API_BASE_URL}/api/me/`,
        {
          method: "GET",
          credentials: "include",
          cache: "no-store",
        }
      );

      if (!userResponse.ok) {
        throw new Error(
          "Unable to verify authenticated session."
        );
      }

      const userData = await userResponse.json();

      const user = userData.user;

      if (!user) {
        throw new Error(
          "User details were not returned."
        );
      }

      const fullName =
        user.name ||
        `${user.firstName || ""} ${user.lastName || ""}`.trim() ||
        user.username ||
        user.email;

      // STEP 5: DISPLAY SUCCESS MESSAGE

      setSuccess(
        `Login successful! Welcome, ${fullName}.`
      );

      setPassword("");

      // STEP 6: REDIRECT TO TRAININGS

      window.location.replace("/#trainings");

    } catch (err) {
      console.error("Login error:", err);

      setError(
        "Unable to complete login. Please check the backend server and try again."
      );

    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="tpiq-home-page">

      {/* =================================
          LEFT SECTION
      ================================= */}

      <section className="tpiq-home-left">

        {/* TALENTPATH IQ BRAND */}

        <header className="tpiq-home-header">

          <a
            href="./home.html"
            className="tpiq-home-brand"
          >

            <img
              src={logo}
              alt="TalentPath IQ Logo"
              className="tpiq-home-logo"
            />

            <span className="tpiq-home-brand-title">
              TalentPath{" "}
              <span className="tpiq-home-iq">
                IQ
              </span>
            </span>

          </a>

        </header>

        {/* PLATFORM INTRODUCTION */}

        <div className="tpiq-home-intro">

          <span className="tpiq-home-platform-label">
            LEARNING & TRAINING PLATFORM
          </span>

          <h1 className="tpiq-home-heading">

            Learn new skills.

            <span>
              Build your future.
            </span>

          </h1>

          <p className="tpiq-home-description">
            Explore industry-relevant courses, strengthen
            your technical skills, and prepare for your
            professional journey with TalentPath IQ.
          </p>

        </div>

        {/* FEATURE CARDS */}

        <div className="tpiq-home-features">

          {features.map((feature) => {
            const Icon = feature.icon;

            return (
              <div
                className="tpiq-home-feature-card"
                key={feature.id}
              >

                <div className="tpiq-home-feature-icon">

                  <Icon
                    size={23}
                    strokeWidth={1.8}
                    aria-hidden="true"
                  />

                </div>

                <div className="tpiq-home-feature-content">

                  <h3>{feature.title}</h3>

                  <p>{feature.description}</p>

                </div>

              </div>
            );
          })}

        </div>

        {/* FOOTER */}

        <footer className="tpiq-home-footer">
          © 2026 TalentPath IQ. All rights reserved.
        </footer>

      </section>

      {/* =================================
          RIGHT SECTION
      ================================= */}

      <main className="tpiq-home-right">

        <div className="tpiq-home-login-card">

          {/* LOGIN INTRODUCTION */}

          <div className="tpiq-home-login-intro">

            <span className="tpiq-home-welcome-label">
              WELCOME BACK
            </span>

            <h2>
              Sign in to TalentPath IQ
            </h2>

            <p>
              Access your training programs and continue
              your learning journey.
            </p>

          </div>

          {/* LOGIN FORM */}

          <form
            className="tpiq-home-login-form"
            onSubmit={handleLogin}
          >

            {/* USERNAME / EMAIL */}

            <div className="tpiq-home-form-group">

              <label htmlFor="identifier">
                USERNAME / EMAIL
              </label>

              <input
                id="identifier"
                name="identifier"
                type="text"
                placeholder="Enter username or email"
                autoComplete="username"
                value={identifier}
                onChange={(e) => {
                  setIdentifier(e.target.value);
                  setError("");
                  setSuccess("");
                }}
                disabled={loading}
                required
              />

            </div>

            {/* PASSWORD */}

            <div className="tpiq-home-form-group">

              <label htmlFor="password">
                PASSWORD
              </label>

              <div className="tpiq-home-password-wrapper">

                <input
                  id="password"
                  name="password"
                  type={showPassword ? "text" : "password"}
                  placeholder="Enter your password"
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => {
                    setPassword(e.target.value);
                    setError("");
                    setSuccess("");
                  }}
                  disabled={loading}
                  required
                />

                {/* SHOW / HIDE PASSWORD */}

                <button
                  type="button"
                  className="tpiq-home-password-toggle"
                  onClick={() => {
                    setShowPassword((previous) => !previous);
                  }}
                  aria-label={
                    showPassword
                      ? "Hide password"
                      : "Show password"
                  }
                  disabled={loading}
                >

                  {showPassword ? (
                    <EyeOff size={19} />
                  ) : (
                    <Eye size={19} />
                  )}

                </button>

              </div>

            </div>

            {/* ERROR MESSAGE */}

            {error && (
              <div
                className="tpiq-home-error"
                role="alert"
              >
                {error}
              </div>
            )}

            {/* SUCCESS MESSAGE */}

            {success && (
              <div
                className="tpiq-home-success"
                role="status"
              >
                {success}
              </div>
            )}

            {/* SIGN IN BUTTON */}

            <button
              type="submit"
              className="tpiq-home-login-button"
              disabled={loading}
            >

              {loading ? "Signing in..." : "Sign in"}

            </button>

          </form>

        </div>

      </main>

    </div>
  );
}
