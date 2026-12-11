import { useEffect, useRef, useState } from "react";
import {
  ChevronDown,
  Check,
  Play,
  FileText,
  Menu,
  X,
} from "lucide-react";
import "./coursecontent.css";
import Submission from "./Submission.jsx";
import Quiz from "./Quiz.jsx";
import Discussion from "./Discussion.jsx";
import "../../sidebar.css";
import logoMark from "../../assets/talentpath-logo.png";
import { getCourseSymbol, formatDate } from "../../utils/courseMeta.js";

const modules = [
  {
    id: 1,
    title: "Introduction to REST",
    lessons: [
      { id: "1.1", title: "What is an API?", duration: "8 min" },
      { id: "1.2", title: "Understanding REST", duration: "12 min" },
    ],
  },
  {
    id: 2,
    title: "HTTP methods",
    lessons: [
      { id: "2.1", title: "Introduction to HTTP", duration: "10 min" },
      { id: "2.2", title: "GET and POST methods", duration: "14 min" },
    ],
  },
  {
    id: 3,
    title: "Status codes",
    lessons: [
      { id: "3.1", title: "Status code families", duration: "8 min" },
      { id: "3.2", title: "Status codes in practice", duration: "12 min" },
      {
        id: "3.3",
        title: "Status code cheat sheet",
        duration: "PDF",
        type: "pdf",
      },
    ],
  },
  {
    id: 4,
    title: "Resources and URIs",
    lessons: [
      { id: "4.1", title: "Understanding resources", duration: "10 min" },
    ],
  },
  {
    id: 5,
    title: "API basics wrap-up",
    lessons: [
      { id: "5.1", title: "REST API knowledge check", duration: "10 min" },
    ],
  },
];
const allLessons = modules.flatMap((module) =>
  module.lessons.map((lesson) => ({
    ...lesson,
    moduleId: module.id,
    moduleTitle: module.title,
  }))
);

// The workspace can be opened from My Learning (an enrolment row with `name` /
// `track`), from the catalogue (a course with `title` / `category`) or directly
// by URL (#course-content/<id>), so accept every shape and resolve the rest from
// the API instead of falling back to a default course.
function readCourseIdFromLocation() {
  const hashMatch = window.location.hash.match(/^#course-content\/(\d+)/);
  if (hashMatch) return Number(hashMatch[1]);
  const queryId = new URLSearchParams(window.location.search).get("courseId");
  return queryId && /^\d+$/.test(queryId) ? Number(queryId) : null;
}

function readWorkspaceTabFromLocation() {
  const match = window.location.hash.match(/^#course-content\/\d+\/(content|submission|quiz|discussion)\/?$/);
  return match?.[1] || "content";
}

function isRatingsReportLocation() {
  return /^#course-content\/\d+\/reports\/?$/.test(window.location.hash);
}

function normalizeWorkspaceCourse(record) {
  if (!record) return null;
  const title = record.title ?? record.name;
  if (!title) return null;
  return {
    id: Number(record.courseId ?? record.id) || null,
    title,
    category: record.category ?? record.track ?? "",
    level: record.level ?? "",
    description: record.description ?? "",
    duration: record.duration ?? "",
  };
}

function CourseContent({ course = null, apiBaseUrl = "/api" }) {
  useEffect(() => {
    const navigationEntry = performance.getEntriesByType("navigation")[0];
    const isPageRefresh = navigationEntry?.type === "reload";
    const isCourseWorkspace =
      window.location.pathname === "/course-content.html";
    const hasCatalogueHash = window.location.hash === "#catalogue";

    if (isPageRefresh && isCourseWorkspace && hasCatalogueHash) {
      window.location.replace("/course-content.html");
    }
  }, []);

  const [selectedLessonId, setSelectedLessonId] = useState(course?.lastLessonId || "1.1");
  const [completedLessons, setCompletedLessons] = useState([]);
  const [progressSaving, setProgressSaving] = useState(false);
  const [progressError, setProgressError] = useState("");
  const [currentUser, setCurrentUser] = useState(null);
  const savingRef = useRef(false);
  const initials = (currentUser?.name || currentUser?.email || "")
    .trim().split(/\s+/).filter(Boolean).slice(0, 2)
    .map((part) => part[0].toUpperCase()).join("") || "…";
  const [loggingOut, setLoggingOut] = useState(false);
  const [logoutError, setLogoutError] = useState("");
  async function getCsrfToken() {
    const response = await fetch(`${apiBaseUrl}/csrf/`, { credentials: "include", cache: "no-store" });
    if (!response.ok) throw new Error("Could not retrieve CSRF token.");
    const { csrfToken } = await response.json();
    if (!csrfToken) throw new Error("CSRF token unavailable.");
    return csrfToken;
  }
  async function handleLogout() {
    if (loggingOut) return;
    setLoggingOut(true);
    setLogoutError("");
    try {
      const token = await getCsrfToken();
      const response = await fetch(`${apiBaseUrl}/logout/`, { method: "POST", credentials: "include", headers: { "X-CSRFToken": token } });
      if (!response.ok && response.status !== 401) throw new Error("Logout failed. Please try again.");
      window.location.replace("/home.html");
    } catch (error) { setLogoutError(error.message); }
    finally { setLoggingOut(false); }
  }
  const courseId = Number(course?.courseId ?? course?.id) || readCourseIdFromLocation();

  // Course details come from the API: seeded from whatever the previous page
  // passed, then confirmed/overwritten by GET /courses/<id>/.
  const [courseInfo, setCourseInfo] = useState(() => normalizeWorkspaceCourse(course));
  const [enrolment, setEnrolment] = useState(null);
  const [loadState, setLoadState] = useState(courseId ? "loading" : "missing");
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    const passed = normalizeWorkspaceCourse(course);
    if (passed) setCourseInfo(passed);
  }, [course]);

  useEffect(() => {
    if (!courseId) {
      setLoadState("missing");
      return undefined;
    }
    let cancelled = false;
    setEnrolment(null);
    setCurrentUser(null);
    setProgressError("");
    setCourseInfo(null);
    setCompletedLessons([]);
    setSelectedLessonId("1.1");
    setActiveModule(1);
    setExpandedModules([1]);
    setLoadState("loading");
    async function loadWorkspace() {
      setLoadState((state) => (state === "ready" ? state : "loading"));
      try {
        const me = await fetch(`${apiBaseUrl}/me/`, { credentials: "include", cache: "no-store" });
        if (cancelled) return;
        if (me.status === 401 || me.status === 403) { window.location.replace("/home.html"); return; }
        if (!me.ok) throw new Error(`Session check failed (${me.status})`);
        const data = await me.json();
        if (cancelled) return;
        if (!data.user) throw new Error("User details unavailable");
        setCurrentUser(data.user);
      } catch (error) {
        if (!cancelled) setLoadState("error");
        return;
      }
      const [courseResult, enrolmentResult] = await Promise.allSettled([
        fetch(`${apiBaseUrl}/courses/${courseId}/`, { credentials: "include", headers: { Accept: "application/json" } }),
        fetch(`${apiBaseUrl}/enrolments/`, { credentials: "include", headers: { Accept: "application/json" } }),
      ]);
      if (cancelled) return;

      if (enrolmentResult.status === "fulfilled" && enrolmentResult.value.status === 401) {
        window.location.replace("/home.html");
        return;
      }
      let record = null;
      if (enrolmentResult.status === "fulfilled" && enrolmentResult.value.ok) {
        try {
          const payload = await enrolmentResult.value.json();
          const records = Array.isArray(payload) ? payload : (payload.results || []);
          record = records.find((item) => Number(item.courseId ?? item.course_id) === courseId) || null;
        } catch (error) {
          console.warn("Unable to read enrolments", error);
          if (!cancelled) setLoadState("error");
          return;
        }
      }
      if (cancelled) return;

      let details = null;
      const notFound = courseResult.status === "fulfilled" && courseResult.value.status === 404;
      if (courseResult.status === "fulfilled" && courseResult.value.ok) {
        try {
          details = normalizeWorkspaceCourse(await courseResult.value.json());
        } catch (error) {
          console.warn("Unable to read course details", error);
        }
      }
      if (cancelled) return;

      // TPIQ-57 AC12: only enrolled students can access a workspace.
      // Do not treat an enrolment API failure as an unenrolled student.
      if (enrolmentResult.status !== "fulfilled" || !enrolmentResult.value.ok) {
        setLoadState("error");
        return;
      }
      if (!record) {
        window.location.replace(`/#course/${courseId}`);
        return;
      }

      // The enrolment embeds the course, so it is a valid fallback source.
      const resolved = details || normalizeWorkspaceCourse(record?.course);
      if (resolved) {
        setCourseInfo({ ...resolved, id: courseId });
        setLoadState("ready");
      } else {
        setLoadState(notFound ? "notfound" : "error");
      }

      if (record) {
        setEnrolment(record);
        const completed = record.completedLessonIds || record.completed_lesson_ids || [];
        setCompletedLessons(Array.isArray(completed) ? [...new Set(completed.filter((id) => allLessons.some((lesson) => lesson.id === id)))] : []);
        const lastLesson = record.lastLessonId || record.last_lesson_id;
        if (lastLesson && allLessons.some((lesson) => lesson.id === lastLesson)) {
          setSelectedLessonId(lastLesson);
          const active = allLessons.find((lesson) => lesson.id === lastLesson);
          setActiveModule(active.moduleId);
          setExpandedModules((current) => current.includes(active.moduleId) ? current : [...current, active.moduleId]);
        }
      }
    }
    loadWorkspace();
    return () => { cancelled = true; };
  }, [apiBaseUrl, courseId, reloadKey]);

  async function saveProgress(lessonId, completedIds) {
    if (!courseId || !enrolment || loadState !== "ready" || savingRef.current || loggingOut) return;
    savingRef.current = true;
    setProgressSaving(true);
    setProgressError("");
    try {
      const csrf = await fetch(`${apiBaseUrl}/csrf/`, { credentials: "include", cache: "no-store" });
      if (!csrf.ok) throw new Error(`CSRF request failed (${csrf.status})`);
      const { csrfToken } = await csrf.json();
      if (!csrfToken) throw new Error("CSRF token unavailable");
      const response = await fetch(`${apiBaseUrl}/enrolments/progress/`, {
        method: "PATCH",
        credentials: "include",
        headers: { "Content-Type": "application/json", Accept: "application/json", "X-CSRFToken": csrfToken },
        body: JSON.stringify({ courseId, lessonId, completedLessonIds: completedIds }),
      });
      if (response.status === 401) { window.location.replace("/home.html"); return; }
      if (!response.ok) throw new Error(`Progress save failed (${response.status})`);
      setCompletedLessons(completedIds);
    } catch (error) {
      console.error("Unable to save lesson progress", error);
      setProgressError(`${error.message}. Please try again.`);
    } finally {
      savingRef.current = false;
      setProgressSaving(false);
    }
  }
  // Start quiz / Retake. Replace the alert with navigation to the
  // quiz-taking screen when TPIQ-74 is built.
  function handleStartQuiz(quiz) {
    window.alert(
      `You are being directed to the quiz-taking page for "${quiz.title}".\n\nThe quiz-taking functionality (TPIQ-74) is coming soon!`
    );
  }

  const [expandedModules, setExpandedModules] = useState([1]);
  // Keep the selected workspace tab in the URL so refresh and browser
  // Back/Forward restore the same tab and course.
  const [activeTab, setActiveTab] = useState(readWorkspaceTabFromLocation);

  useEffect(() => {
    function syncWorkspaceTabFromUrl() {
      setActiveTab(readWorkspaceTabFromLocation());
    }
    window.addEventListener("hashchange", syncWorkspaceTabFromUrl);
    return () => window.removeEventListener("hashchange", syncWorkspaceTabFromUrl);
  }, []);

  function selectWorkspaceTab(tab) {
    setActiveTab(tab);
    if (courseId) {
      const nextHash = `#course-content/${courseId}/${tab}`;
      if (window.location.hash !== nextHash) {
        window.location.hash = nextHash;
      }
    }
  }
  const [activeModule, setActiveModule] = useState(1);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [dueCount, setDueCount] = useState(0);
  const [ratingOpen, setRatingOpen] = useState(false);
  const [ratingStars, setRatingStars] = useState(0);
  const [ratingComment, setRatingComment] = useState("");
  const [savedRating, setSavedRating] = useState(null);
  const [ratingSaving, setRatingSaving] = useState(false);
  const [ratingError, setRatingError] = useState("");
  const [ratingToast, setRatingToast] = useState(false);
  const [ratingHover, setRatingHover] = useState(0);
  const [showRatingSummary, setShowRatingSummary] = useState(isRatingsReportLocation);
  const [ratingSummary, setRatingSummary] = useState(null);
  const [ratingFeedback, setRatingFeedback] = useState([]);
  const [feedbackTotalPages, setFeedbackTotalPages] = useState(1);
  const [feedbackSort, setFeedbackSort] = useState("newest");
  const [feedbackStars, setFeedbackStars] = useState("");
  const [feedbackPage, setFeedbackPage] = useState(1);
  const ratingLabels = ["", "Poor", "Fair", "Average", "Good", "Excellent"];

  useEffect(() => {
    function syncRatingsViewFromUrl() {
      setShowRatingSummary(isRatingsReportLocation());
    }

    window.addEventListener("hashchange", syncRatingsViewFromUrl);
    return () => window.removeEventListener("hashchange", syncRatingsViewFromUrl);
  }, []);

  useEffect(() => {
    if (!courseId || loadState !== "ready") return;
    let cancelled = false;
    setSavedRating(null);
    fetch(`${apiBaseUrl}/courses/${courseId}/rating/`, { credentials: "include", cache: "no-store", headers: { Accept: "application/json" } })
      .then(async (response) => {
        if (response.status === 404) return null;
        if (!response.ok) throw new Error("Could not load your rating.");
        return response.json();
      })
      .then((data) => { if (!cancelled) setSavedRating(data); })
      .catch((error) => console.warn(error));
    return () => { cancelled = true; };
  }, [apiBaseUrl, courseId, loadState]);

  useEffect(() => {
    if (!ratingToast) return undefined;
    const timer = window.setTimeout(() => setRatingToast(false), 4000);
    return () => window.clearTimeout(timer);
  }, [ratingToast]);

  useEffect(() => {
    if (!showRatingSummary || !courseId || loadState !== "ready" || !currentUser?.canViewReports) return;
    setRatingSummary(null);
    setRatingError("");
    const params = new URLSearchParams({ sort: feedbackSort, page: String(feedbackPage) });
    if (feedbackStars) params.set("stars", feedbackStars);
    Promise.all([
      fetch(`${apiBaseUrl}/courses/${courseId}/ratings/summary/`, { credentials: "include", cache: "no-store" }),
      fetch(`${apiBaseUrl}/courses/${courseId}/ratings/?${params.toString()}`, { credentials: "include", cache: "no-store" }),
    ]).then(async ([summaryResponse, feedbackResponse]) => {
      if (!summaryResponse.ok || !feedbackResponse.ok) throw new Error("Program Lead access is unavailable.");
      const [summary, feedback] = await Promise.all([summaryResponse.json(), feedbackResponse.json()]);
      setRatingSummary(summary); setRatingFeedback(feedback.results || []); setFeedbackTotalPages(feedback.totalPages || 1);
    }).catch((error) => setRatingError(error.message));
  }, [apiBaseUrl, courseId, showRatingSummary, feedbackSort, feedbackStars, feedbackPage, loadState, currentUser?.canViewReports]);

  async function submitCourseRating() {
    if (!ratingStars || ratingSaving) return;
    setRatingSaving(true); setRatingError("");
    try {
      const response = await fetch(`${apiBaseUrl}/courses/${courseId}/rating/`, {
        method: "PUT", credentials: "include", headers: { "Content-Type": "application/json", Accept: "application/json", "X-CSRFToken": await getCsrfToken() },
        body: JSON.stringify({ stars: ratingStars, comment: ratingComment }),
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail || payload.stars?.[0] || payload.comment?.[0] || "Couldn't save your rating. Try again.");
      setSavedRating(payload); setRatingOpen(false); setRatingToast(true);
    } catch (error) { setRatingError(error.message || "Couldn't save your rating. Try again."); }
    finally { setRatingSaving(false); }
  }

  function openRatingDialog() {
    setRatingStars(savedRating?.stars || 0);
    setRatingComment(savedRating?.comment || "");
    setRatingError("");
    setRatingHover(0);
    setRatingOpen(true);
  }

  function closeRatingDialog() {
    if (ratingSaving) return;

    // Cancel and Escape must leave the trigger button in the same visual state.
    if (document.activeElement instanceof HTMLElement) {
      document.activeElement.blur();
    }

    setRatingHover(0);
    setRatingOpen(false);
    setRatingStars(savedRating?.stars || 0); setRatingComment(savedRating?.comment || "");
    setRatingError("");
  }

  useEffect(() => {
    if (!ratingOpen) return undefined;

    function onKeyDown(event) {
      if (event.key === "Escape" && !ratingSaving) {
        event.preventDefault();
        closeRatingDialog();
      }
    }

    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [ratingOpen, ratingSaving]);

  // Prevent the course workspace behind the rating dialog from scrolling.
  useEffect(() => {
    if (!ratingOpen) return undefined;

    const previousBodyOverflow = document.body.style.overflow;
    const previousHtmlOverflow = document.documentElement.style.overflow;

    document.body.style.overflow = "hidden";
    document.documentElement.style.overflow = "hidden";

    return () => {
      document.body.style.overflow = previousBodyOverflow;
      document.documentElement.style.overflow = previousHtmlOverflow;
    };
  }, [ratingOpen]);

  useEffect(() => {
    document.title = courseInfo?.title
      ? `${courseInfo.title} | TalentPath IQ`
      : "Course workspace | TalentPath IQ";
  }, [courseInfo?.title]);

  const courseTitle = courseInfo?.title || "";
  const enrolledOn = formatDate(enrolment?.enrolledAt ?? enrolment?.enrolled_at);

  const selectedLesson =
    allLessons.find((lesson) => lesson.id === selectedLessonId) ||
    allLessons[0];
  const selectedIndex = allLessons.findIndex(
    (lesson) => lesson.id === selectedLessonId
  );
  const totalLessons = allLessons.length;
  const completedCount = completedLessons.length;
  const progress =
    totalLessons === 0
      ? 0
      : Math.round((completedCount / totalLessons) * 100);

  function toggleModule(moduleId) {
    if (savingRef.current) return;
    setActiveModule(moduleId);

    const clickedModule = modules.find(
      (module) => module.id === moduleId
    );

    if (clickedModule && clickedModule.lessons.length > 0) {
      setSelectedLessonId(clickedModule.lessons[0].id);
      saveProgress(clickedModule.lessons[0].id, completedLessons);
      selectWorkspaceTab("content");
    }
    setExpandedModules((current) =>
      current.includes(moduleId)
        ? current.filter((id) => id !== moduleId)
        : [...current, moduleId]
    );
  }

  function selectLesson(lesson) {
    if (savingRef.current) return;
    setSelectedLessonId(lesson.id);
    saveProgress(lesson.id, completedLessons);
    setActiveModule(lesson.moduleId);
    selectWorkspaceTab("content");

    setExpandedModules((current) =>
      current.includes(lesson.moduleId)
        ? current
        : [...current, lesson.moduleId]
    );
  }

  function toggleComplete() {
    if (savingRef.current) return;
    const next = completedLessons.includes(selectedLessonId)
      ? completedLessons.filter((id) => id !== selectedLessonId)
      : [...completedLessons, selectedLessonId];
    saveProgress(selectedLessonId, next);
  }

  function completeWatchedVideo() {
    if (savingRef.current || completedLessons.includes(selectedLessonId)) return;
    const next = [...completedLessons, selectedLessonId];
    saveProgress(selectedLessonId, next);
  }

  function goToLesson(direction) {
    const nextIndex = selectedIndex + direction;

    if (nextIndex >= 0 && nextIndex < allLessons.length) {
      selectLesson(allLessons[nextIndex]);
    }
  }

  return (
    <div className="cc-page">
      <div
        className={`cc-overlay ${sidebarOpen ? "show" : ""}`}
        onClick={() => setSidebarOpen(false)}
      />

      <div className="cc-app-layout">
        {/* SIDEBAR */}
        <aside className={`cc-sidebar ${sidebarOpen ? "open" : ""}`}>
          <a href="/#trainings" className="cc-brand" aria-label="TalentPath IQ home">
            <img src={logoMark} alt="TalentPath IQ" />
            <span className="wordmark">
              <span>TalentPath</span>
              <b>IQ</b>
            </span>
          </a>
          <button
            className="cc-close-sidebar"
            onClick={() => setSidebarOpen(false)}
            aria-label="Close menu"
          >
            <X size={20} />
          </button>

          <nav className="cc-primary-nav">
            <a className="cc-nav-link active" href="/#trainings">
              <span className="nav-icon">
                <svg width="25" height="25" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <path d="m2 10 10-5 10 5-10 5-10-5Z" />
                  <path d="M6 12v5c3.5 2.5 8.5 2.5 12 0v-5" />
                  <path d="M22 10v6" />
                </svg>
              </span>
              <span>Trainings</span>
            </a>
          </nav>

          {/* MY ACCOUNT */}
          <div className="cc-sidebar-bottom">
            <a href="/#account" className="cc-account-link">
              <span className="cc-avatar">{initials}</span>
              <span className="cc-account-text">My Account</span>
              <span className="account-chevron">›</span>
            </a>

            <button
              className="sidebar-logout-button"
              type="button"
              onClick={handleLogout}
              disabled={loggingOut}
            >
              <svg width="20" height="20" viewBox="0 0 24 24"
                fill="none" stroke="currentColor" strokeWidth="1.8"
                strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <path d="M10 17l5-5-5-5" />
                <path d="M15 12H3" />
                <path d="M15 3h4a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-4" />
              </svg>
              <span>{loggingOut ? "Logging out…" : "Log out"}</span>
            </button>
            {logoutError && (
              <p role="alert" style={{ color: "#fecaca", fontSize: 12, padding: "4px 12px" }}>{logoutError}</p>
            )}

            <div className="cc-sidebar-copyright">
              © 2026 TalentPath IQ
            </div>
          </div>
        </aside>

        {/* MAIN CONTENT */}
        <main className="cc-main">
          <header className={`cc-topbar${showRatingSummary ? " cc-reports-topbar" : ""}`}>
            <button
              className="cc-mobile-menu"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open menu"
            >
              <Menu size={22} />
            </button>

            {showRatingSummary && currentUser?.canViewReports && (
              <div className="cc-reports-heading">
                <h1>Program Lead: view ratings &amp; feedback</h1>
                <span>Program Lead and above only</span>
              </div>
            )}
            <nav className="cc-breadcrumb" aria-label="Breadcrumb">
              {showRatingSummary ? (
                <>
                  <span className="cc-breadcrumb-item">HOME</span>
                  <span className="cc-breadcrumb-separator">/</span>
                  <span className="cc-breadcrumb-item">REPORTS</span>
                  <span className="cc-breadcrumb-separator">/</span>
                  <span className="cc-breadcrumb-item">COURSES</span>
                  <span className="cc-breadcrumb-separator">/</span>
                  <strong className="cc-breadcrumb-current" aria-current="page">{courseTitle || "Loading course…"}</strong>
                </>
              ) : (
                <>
              <span className="cc-breadcrumb-item">HOME</span>
              <span className="cc-breadcrumb-separator">/</span>
              <span className="cc-breadcrumb-item">TRAININGS</span>
              <span className="cc-breadcrumb-separator">/</span>
              <span className="cc-breadcrumb-item">COURSES</span>
              <span className="cc-breadcrumb-separator">/</span>
              <span className="cc-breadcrumb-item">MY LEARNING</span>
              <span className="cc-breadcrumb-separator">/</span>
              <strong className="cc-breadcrumb-current" aria-current="page">
                {courseTitle || (loadState === "loading" ? "Loading course…" : "Course unavailable")}
              </strong>
                </>
              )}
            </nav>

            {!showRatingSummary && <a href="/#my-learning" className="cc-back-learning">
              ← Back to My Learning
            </a>}
            {currentUser?.canViewReports && (
              <button
                type="button"
                className="cc-topbar-ratings-button"
                onClick={() => {
                  const nextShowRatings = !showRatingSummary;
                  setShowRatingSummary(nextShowRatings);

                  if (courseId) {
                    const nextHash = nextShowRatings
                      ? `#course-content/${courseId}/reports`
                      : `#course-content/${courseId}/${activeTab}`;
                    if (window.location.hash !== nextHash) {
                      window.location.hash = nextHash;
                    }
                  }
                }}
                aria-expanded={showRatingSummary}
              >
                {showRatingSummary ? "Back to course" : "Lead View"}
              </button>
            )}
          </header>

          <div className="cc-workspace">
            {!showRatingSummary && <>
            {/* COURSE SUMMARY */}
            <section className="cc-course-summary" aria-busy={loadState === "loading" && !courseInfo}>
              <div className="cc-course-summary-left">
                {courseInfo ? (
                  <div className="cc-course-symbol" aria-hidden="true">
                    {getCourseSymbol(courseInfo)}
                  </div>
                ) : (
                  <div className="cc-course-symbol cc-skeleton" aria-hidden="true" />
                )}

                <div className="cc-course-heading">
                  {courseInfo ? (
                    <>
                      <div className="cc-course-category">
                        {[courseInfo.category, courseInfo.level].filter(Boolean).join(" · ")}
                      </div>
                      <h1>{courseInfo.title}</h1>
                      {enrolledOn ? <p>Enrolled {enrolledOn}</p> : courseInfo.duration ? <p>{courseInfo.duration}</p> : null}
                    </>
                  ) : loadState === "loading" ? (
                    <>
                      <div className="cc-skeleton cc-skeleton-line short" />
                      <div className="cc-skeleton cc-skeleton-line" />
                    </>
                  ) : (
                    <div role="alert">
                      <h1>We couldn’t load this course</h1>
                      <p>
                        {loadState === "missing"
                          ? "No course was selected. Open a course from My Learning."
                          : loadState === "notfound"
                            ? "This course isn’t available. Go back to My Learning and choose another course."
                            : "Check your connection and try again."}
                      </p>
                      {loadState === "error" && (
                        <button
                          type="button"
                          className="cc-retry-button"
                          onClick={() => setReloadKey((key) => key + 1)}
                        >
                          Try again
                        </button>
                      )}
                    </div>
                  )}
                </div>
              </div>

              {courseInfo && (
                <div className="cc-summary-right">
                  <div className="cc-summary-progress">
                    <div className="cc-summary-progress-text">
                      <strong>Course progress</strong>
                      <span>
                        {progress}% · {completedCount} of {totalLessons} lessons
                      </span>
                    </div>

                    <div className="cc-progress-bar">
                      <div
                        className="cc-progress-value"
                        style={{ width: `${progress}%` }}
                      />
                    </div>
                  </div>
                  {enrolment && (
                    <div className="cc-rating-header">
                      {savedRating ? (
                        <div className="cc-your-rating"><small>YOUR RATING</small><span aria-label={`${savedRating.stars} out of 5 stars`}>{"★".repeat(savedRating.stars)}<i>{"☆".repeat(5 - savedRating.stars)}</i></span><button type="button" onClick={openRatingDialog}>Edit rating</button></div>
                      ) : <button type="button" className="cc-rate-course-button" onClick={openRatingDialog}>☆ Rate this course</button>}
                    </div>
                  )}
                </div>
              )}
            </section>
            </>}

            {showRatingSummary ? (
              <section className="cc-ratings-standalone-page" aria-label="Ratings and feedback">
                <div className="cc-rating-summary" aria-label="Ratings and feedback summary">
                  {currentUser?.canViewReports && (
                    <div className="cc-ratings-card-heading">
                      <div>
                        <h2>Ratings &amp; feedback</h2>
                        <p>Visible to Program Lead and above · {courseTitle}</p>
                      </div>
                      <span className="cc-program-lead-badge">Program Lead view</span>
                    </div>
                  )}
                  {loadState === "loading" ? (
                    <p>Loading ratings…</p>
                  ) : !currentUser?.canViewReports ? (
                    <p>Program Lead access required. <a href={`/#course-content/${courseId}/content`}>Back to course</a></p>
                  ) : !ratingSummary ? (
                    <p>{ratingError || "Loading ratings…"}</p>
                  ) : ratingSummary.count === 0 ? (
                    <div className="cc-ratings-empty-state">No ratings yet</div>
                  ) : (
                    <>
                      <div className="cc-rating-summary-top">
                        <div className="cc-rating-overview">
                          <strong>{Number(ratingSummary.average).toFixed(1)}</strong>
                          <div className="cc-summary-stars">{"★".repeat(Math.round(Number(ratingSummary.average || 0)))}{"☆".repeat(5 - Math.round(Number(ratingSummary.average || 0)))}</div>
                          <p>{ratingSummary.count} ratings · {ratingSummary.withComments} with comments</p>
                        </div>
                        <div className="cc-distribution">
                          {[5, 4, 3, 2, 1].map((star) => (
                            <div key={star}>
                              <span>{star} ★</span>
                              <div><i style={{ width: `${ratingSummary.count ? (Number(ratingSummary.distribution[String(star)] || 0) / ratingSummary.count) * 100 : 0}%` }} /></div>
                              <span>{ratingSummary.distribution[String(star)] || 0}</span>
                            </div>
                          ))}
                        </div>
                      </div>
                      <div className="cc-feedback-controls">
                        <strong>Recent feedback</strong>
                        <label>Sort:
                          <select value={feedbackSort} onChange={(e) => { setFeedbackSort(e.target.value); setFeedbackPage(1); }}>
                            <option value="newest">Newest</option><option value="oldest">Oldest</option><option value="highest">Highest</option><option value="lowest">Lowest</option>
                          </select>
                        </label>
                        <label>Filter:
                          <select value={feedbackStars} onChange={(e) => { setFeedbackStars(e.target.value); setFeedbackPage(1); }}>
                            <option value="">All stars</option>{[5, 4, 3, 2, 1].map((n) => <option key={n} value={n}>{n} stars</option>)}
                          </select>
                        </label>
                      </div>
                      {ratingFeedback.length ? ratingFeedback.map((item) => (
                        <article className="cc-feedback-item" key={item.id}>
                          <span>{"★".repeat(item.stars)}<i>{"☆".repeat(5 - item.stars)}</i></span>
                          <div><p>{item.comment}</p><small>{item.studentName || "Student"} {item.cohort && `· ${item.cohort}`} · {item.updatedAt ? new Date(item.updatedAt).toLocaleDateString() : ""} {item.edited ? "· edited" : ""}</small></div>
                        </article>
                      )) : <p className="cc-ratings-no-comments">No written feedback yet.</p>}
                      {feedbackTotalPages > 1 && <div className="cc-feedback-pagination">
                        <button type="button" disabled={feedbackPage <= 1} onClick={() => setFeedbackPage((p) => p - 1)}>Previous</button>
                        <span>Page {feedbackPage} of {feedbackTotalPages}</span>
                        <button type="button" disabled={feedbackPage >= feedbackTotalPages} onClick={() => setFeedbackPage((p) => p + 1)}>Next</button>
                      </div>}
                    </>
                  )}
                </div>
              </section>
            ) : loadState === "ready" && enrolment && courseInfo && (
            <>
            {/* TABS */}
            <div className="cc-tabs">
              <button
                className={activeTab === "content" ? "selected" : ""}
                onClick={() => selectWorkspaceTab("content")}
              >
                Content
              </button>

              <button
                className={activeTab === "submission" ? "selected" : ""}
                onClick={() => selectWorkspaceTab("submission")}
              >
                Submission
                {dueCount > 0 && (
                  <span className="cc-due-badge">{dueCount} due</span>
                )}
              </button>

              <button
                className={activeTab === "quiz" ? "selected" : ""}
                onClick={() => selectWorkspaceTab("quiz")}
              >
                Quiz
              </button>
              <button
                className={activeTab === "discussion" ? "selected" : ""}
                onClick={() => selectWorkspaceTab("discussion")}
              >
                Discussion
              </button>
            </div>

            {/* CONTENT TAB */}
            {activeTab === "content" && (
              <section className="cc-content-layout">
                {/* MODULE LIST */}
                <div className="cc-module-panel">
                  {modules.map((module) => {
                    const expanded = expandedModules.includes(module.id);
                    const moduleCompletedCount =
                      module.lessons.filter((lesson) =>
                        completedLessons.includes(lesson.id)
                      ).length;
                    const moduleComplete =
                      moduleCompletedCount === module.lessons.length;
                    const isActive = activeModule === module.id;
                    return (
                      <div className="cc-module-group" key={module.id}>
                        <button
                          className="cc-module-row"
                          onClick={() => toggleModule(module.id)}
                          aria-expanded={expanded}
                        >
                          <span
                            className={`cc-module-number ${
                              isActive
                                ? "current"
                                : moduleComplete
                                  ? "complete"
                                  : ""
                            }`}
                          >
                            {isActive ? (
                              module.id
                            ) : moduleComplete ? (
                              <Check size={17} />
                            ) : (
                              module.id
                            )}
                          </span>

                          <span className="cc-module-name">
                            {module.id}. {module.title}
                          </span>

                          <span className="cc-module-progress">
                            {moduleCompletedCount}/{module.lessons.length}
                          </span>

                          <ChevronDown
                            size={16}
                            className={expanded ? "rotated" : ""}
                          />
                        </button>

                        {/* LESSON LIST */}
                        {expanded && (
                          <div className="cc-lesson-list">
                            {module.lessons.map((lesson) => {
                              const active =
                                selectedLessonId === lesson.id;

                              const completed =
                                completedLessons.includes(lesson.id);
                              return (
                                <button
                                  key={lesson.id}
                                  className={`cc-lesson-row ${
                                    active ? "active" : ""
                                  }`}
                                  onClick={() =>
                                    selectLesson({
                                      ...lesson,
                                      moduleId: module.id,
                                    })
                                  }
                                >
                                  <span className="cc-lesson-leading">
                                    {completed ? (
                                      <Check size={15} />
                                    ) : lesson.type === "pdf" ? (
                                      <FileText size={15} />
                                    ) : (
                                      <Play
                                        size={13}
                                        fill={active ? "currentColor" : "none"}
                                      />
                                    )}
                                  </span>

                                  <span className="cc-lesson-title">
                                    {lesson.id} {lesson.title}
                                  </span>

                                  <span className="cc-lesson-time">
                                    {lesson.duration}
                                  </span>
                                </button>
                              );
                            })}
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>

                {/* LESSON PANEL */}
                <div className="cc-lesson-panel">
                  {/* VIDEO PLAYER */}
                  <div className="cc-video-player">
                    <video
                      className="cc-video"
                      controls
                      playsInline
                      preload="metadata"
                      onPlay={() => saveProgress(selectedLessonId, completedLessons)}
                      onEnded={completeWatchedVideo}
                    >
                      <source
                        src="/videos/rest-api-demo.mp4"
                        type="video/mp4"
                      />
                      Your browser does not support HTML video.
                    </video>
                  </div>

                  {/* LESSON DETAILS */}
                  <div className="cc-lesson-details">
                    <div className="cc-lesson-eyebrow">
                      MODULE {selectedLesson.moduleId} · LESSON{" "}
                      {selectedLesson.id.split(".")[1]}
                    </div>

                    <h2>{selectedLesson.title}</h2>

                    <p>
                      {courseInfo?.description ||
                        `Continue learning ${courseTitle} with this lesson.`}
                    </p>

                    <button
                      className="cc-pdf-resource"
                      onClick={() =>
                        alert("Connect your PDF file to open this resource.")
                      }
                    >
                      <span className="cc-pdf-label">PDF</span>
                      <strong>
                        status-codes-examples.pdf · 420 KB
                      </strong>
                    </button>
                  </div>

                  {progressError && <p role="alert">{progressError}</p>}
                  {/* LESSON BUTTONS */}
                  <div className="cc-lesson-footer">
                    <button
                      className="cc-action-button previous"
                      onClick={() => goToLesson(-1)}
                      disabled={progressSaving || selectedIndex === 0}
                    >
                      ← Previous
                    </button>

                    <button
                      className="cc-action-button complete"
                      onClick={toggleComplete}
                      disabled={progressSaving}
                    >
                      {completedLessons.includes(selectedLessonId)
                        ? "Completed ✓"
                        : progressSaving ? "Saving…" : "Mark as complete"}
                    </button>

                    <button
                      className="cc-action-button next"
                      onClick={() => goToLesson(1)}
                      disabled={progressSaving || selectedIndex === allLessons.length - 1}
                    >
                      Next lesson →
                    </button>
                  </div>
                </div>
              </section>
            )}

            {/* SUBMISSION (TPIQ-57-B) - kept mounted so selected files survive tab switches */}
            <div
              className="cc-submission-tab"
              style={{ display: activeTab === "submission" ? "block" : "none" }}
            >
              <Submission onDueCountChange={setDueCount} courseId={courseId} apiBaseUrl={apiBaseUrl} />
            </div>

            {/* QUIZ (TPIQ-57-C) */}
            {activeTab === "quiz" && (
              <Quiz
                modules={modules}
                completedLessons={completedLessons}
                onStartQuiz={handleStartQuiz}
                courseId={courseId}
                apiBaseUrl={apiBaseUrl}
              />
            )}
            {activeTab === "discussion" && (
              <Discussion courseId={courseId} apiBaseUrl={apiBaseUrl} />
            )}
            </>
            )}
          </div>
          {ratingOpen && (
            <div className="cc-rating-overlay" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) closeRatingDialog(); }}>
              <section className="cc-rating-dialog" role="dialog" aria-modal="true" aria-labelledby="cc-rating-title">
                <h2 id="cc-rating-title">{savedRating ? "Edit your rating" : `Rate ${courseTitle}`}</h2>
                <p className="cc-rating-intro">Your rating helps the college improve this course. You can change it later.</p>
                <label className="cc-rating-label">Your rating <b>*</b></label>
                <div className="cc-rating-stars" onMouseLeave={() => setRatingHover(0)}>
                  {[1,2,3,4,5].map((star) => <button type="button" key={star} aria-label={`${star} stars`} aria-pressed={ratingStars === star} onMouseEnter={() => setRatingHover(star)} onFocus={() => setRatingHover(star)} onClick={() => setRatingStars(star)} className={(star <= (ratingHover || ratingStars) ? "active" : "")}>★</button>)}
                  <span>{(ratingHover || ratingStars) ? `${ratingHover || ratingStars} of 5 · ${ratingLabels[ratingHover || ratingStars]}` : "Select a rating"}</span>
                </div>
                <label className="cc-rating-label" htmlFor="cc-rating-comment">Written feedback <span>(optional)</span></label>
                <textarea id="cc-rating-comment" maxLength={1000} rows={4} value={ratingComment} onChange={(event) => setRatingComment(event.target.value.slice(0, 1000))} placeholder="What worked well? What could be better?" />
                <div className="cc-rating-helper"><span>Visible to trainers and Program Leads. Don't include personal information.</span><span>{ratingComment.length} / 1000</span></div>
                <div className="cc-rating-actions"><button type="button" onClick={closeRatingDialog} disabled={ratingSaving}>Cancel</button><button type="button" className="primary" onClick={submitCourseRating} disabled={!ratingStars || ratingSaving}>{ratingSaving ? "Saving…" : savedRating ? "Save changes" : "Submit rating"}</button></div>
                {ratingError && <p className="cc-rating-error" role="alert">{ratingError}</p>}
              </section>
            </div>
          )}
          {ratingToast && (
            <div className="cc-rating-toast" role="status" aria-live="polite">
              <span className="cc-rating-toast-icon" aria-hidden="true">
                <Check size={18} strokeWidth={3} />
              </span>
              <span>Thanks! Your rating has been saved.</span>
            </div>
          )}
        </main>
      </div>
    </div>
  );
}

export default CourseContent;
