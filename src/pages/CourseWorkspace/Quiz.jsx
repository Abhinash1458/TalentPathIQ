import { useEffect, useState } from "react";
import { CircleHelp, Lock } from "lucide-react";

import "./Quiz.css";

/* =========================================
   QUIZ COMPONENT (TPIQ-57-C)

   Quiz metadata and student-specific attempt
   summaries are loaded from Django/PostgreSQL
   using authenticated sessions.
========================================= */

function Quiz({
  modules,
  completedLessons,
  onStartQuiz,
  courseId,
  apiBaseUrl = "/api",
}) {
  const [quizzes, setQuizzes] = useState([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [retryCount, setRetryCount] = useState(0);

  /* =========================================
     LOAD STUDENT-SPECIFIC QUIZZES
  ========================================= */

  useEffect(() => {
    const controller = new AbortController();
    let cancelled = false;

    async function loadQuizzes() {
      if (!courseId) {
        setQuizzes([]);
        setLoading(false);
        return;
      }

      setLoading(true);
      setLoadError("");
      setQuizzes([]);

      try {
        const response = await fetch(
          `${apiBaseUrl}/quizzes/?courseId=${encodeURIComponent(courseId)}`,
          {
            method: "GET",
            credentials: "include",
            cache: "no-store",
            headers: {
              Accept: "application/json",
            },
            signal: controller.signal,
          }
        );

        /* ---------- SESSION VALIDATION ---------- */

        if (response.status === 401 || response.status === 403) {
          const sessionResponse = await fetch(
            `${apiBaseUrl}/me/`,
            {
              method: "GET",
              credentials: "include",
              cache: "no-store",
              headers: {
                Accept: "application/json",
              },
              signal: controller.signal,
            }
          );

          if (cancelled) return;

          if (
            sessionResponse.status === 401 ||
            sessionResponse.status === 403
          ) {
            window.location.replace("/home.html");
            return;
          }

          if (!sessionResponse.ok) {
            throw new Error(
              "Unable to verify your session. Please try again."
            );
          }

          throw new Error(
            "You do not have permission to access these quizzes."
          );
        }

        if (!response.ok) {
          throw new Error(
            `Quizzes could not be loaded (${response.status}).`
          );
        }

        const payload = await response.json();

        const records = Array.isArray(payload)
          ? payload
          : payload.results || [];

        if (!cancelled) {
          setQuizzes(records);
        }
      } catch (error) {
        if (error.name === "AbortError") return;

        if (!cancelled) {
          setQuizzes([]);
          setLoadError(
            error.message || "Unable to load quizzes."
          );
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    loadQuizzes();

    return () => {
      cancelled = true;
      controller.abort();
    };
  }, [courseId, apiBaseUrl, retryCount]);

  /* =========================================
     REFRESH QUIZZES WHEN WINDOW GAINS FOCUS
  ========================================= */

  useEffect(() => {
    function handleWindowFocus() {
      setRetryCount((previous) => previous + 1);
    }

    window.addEventListener("focus", handleWindowFocus);

    return () => {
      window.removeEventListener(
        "focus",
        handleWindowFocus
      );
    };
  }, []);

  /* =========================================
     QUIZ LOCK VALIDATION
  ========================================= */

  function isQuizLocked(quiz) {
    if (!quiz.lockedUntilModule) {
      return false;
    }

    const requiredModule = (modules || []).find(
      (module) =>
        Number(module.id) ===
        Number(quiz.lockedUntilModule)
    );

    if (!requiredModule) {
      return true;
    }

    const completedIds = new Set(
      (completedLessons || []).map(String)
    );

    return !(requiredModule.lessons || []).every(
      (lesson) => completedIds.has(String(lesson.id))
    );
  }

  /* =========================================
     QUIZ ACTION
  ========================================= */

  function getQuizAction(quiz, attempt) {
    if (isQuizLocked(quiz)) {
      return "Locked";
    }

    const attemptsAllowed = Number(
      quiz.attemptsAllowed || 0
    );

    if (attempt.attemptsUsed >= attemptsAllowed) {
      return null;
    }

    if (attempt.attemptsUsed === 0) {
      return "Start quiz";
    }

    return "Retake";
  }

  /* =========================================
     QUIZ STATUS
  ========================================= */

  function getQuizStatus(quiz, attempt) {
    if (attempt.attemptsUsed === 0) {
      return "Not attempted";
    }

    if (attempt.bestScore === null) {
      return "Score unavailable";
    }

    return attempt.bestScore >= Number(quiz.passMark)
      ? "Passed"
      : "Failed";
  }

  /* =========================================
     START QUIZ VALIDATION
  ========================================= */

  function handleQuizAction(quiz, attempt) {
    if (isQuizLocked(quiz)) {
      return;
    }

    if (
      attempt.attemptsUsed >=
      Number(quiz.attemptsAllowed || 0)
    ) {
      return;
    }

    if (typeof onStartQuiz === "function") {
      onStartQuiz(quiz);
    }
  }

  /* =========================================
     LOADING STATE
  ========================================= */

  if (loading) {
    return (
      <section
        className="cc-quiz-container"
        aria-busy="true"
      >
        <p>Loading quizzes…</p>
      </section>
    );
  }

  /* =========================================
     ERROR STATE
  ========================================= */

  if (loadError) {
    return (
      <section className="cc-quiz-container">
        <p role="alert">{loadError}</p>

        <button
          type="button"
          onClick={() =>
            setRetryCount((previous) => previous + 1)
          }
        >
          Try again
        </button>
      </section>
    );
  }

  /* =========================================
     EMPTY STATE (AC 6)
  ========================================= */

  if (quizzes.length === 0) {
    return (
      <section className="cc-quiz-container">
        <div className="cc-quiz-empty">
          <div className="cc-quiz-empty-icon">
            <CircleHelp size={28} />
          </div>

          <h2>No quizzes for this course yet</h2>
        </div>
      </section>
    );
  }

  /* =========================================
     QUIZ LIST
  ========================================= */

  return (
    <section className="cc-quiz-container">
      {quizzes.map((quiz, index) => {
        const attempt = {
          attemptsUsed: Number(
            quiz.attemptsUsed || 0
          ),

          bestScore:
            quiz.bestScore == null
              ? null
              : Number(quiz.bestScore),
        };

        const locked = isQuizLocked(quiz);

        const attempted =
          attempt.attemptsUsed > 0;

        const action = getQuizAction(
          quiz,
          attempt
        );

        const status = getQuizStatus(
          quiz,
          attempt
        );

        return (
          <div
            className="cc-quiz-row"
            key={quiz.id}
          >
            {/* QUIZ INFORMATION */}

            <div className="cc-quiz-info">
              <h3>
                Quiz {index + 1} · {quiz.title}
              </h3>

              <p>
                {quiz.questions} questions ·{" "}
                {quiz.timeLimit} min · Pass mark{" "}
                {quiz.passMark}/{quiz.questions} ·
                Attempts{" "}
                {attempt.attemptsUsed}/
                {quiz.attemptsAllowed}
              </p>

              {locked && (
                <span className="cc-quiz-lock-reason">
                  Unlocks when you complete Module{" "}
                  {quiz.lockedUntilModule}
                </span>
              )}
            </div>

            {/* QUIZ RESULT */}

            <div
              className={`cc-quiz-result ${
                locked ? "cc-locked" : ""
              }`}
            >
              {locked ? (
                <>
                  <Lock size={16} />

                  <span>Locked</span>
                </>
              ) : attempted ? (
                <>
                  <strong>
                    {attempt.bestScore === null
                      ? "—"
                      : `${attempt.bestScore}/${quiz.questions}`}
                  </strong>

                  <span
                    className={
                      status === "Passed"
                        ? "cc-quiz-passed"
                        : status === "Failed"
                          ? "cc-quiz-failed"
                          : ""
                    }
                  >
                    Best score · {status}
                  </span>
                </>
              ) : (
                <span>Not attempted</span>
              )}
            </div>

            {/* QUIZ ACTION BUTTON */}

            <div className="cc-quiz-action">
              {action && (
                <button
                  type="button"
                  className={`cc-quiz-button ${
                    action === "Start quiz"
                      ? "cc-start-button"
                      : action === "Retake"
                        ? "cc-retake-button"
                        : "cc-locked-button"
                  }`}
                  disabled={locked}
                  onClick={() =>
                    handleQuizAction(quiz, attempt)
                  }
                >
                  {action}
                </button>
              )}

              {!locked && action === null && (
                <span className="cc-attempts-exhausted">
                  No attempts remaining
                </span>
              )}
            </div>
          </div>
        );
      })}
    </section>
  );
}

export default Quiz;