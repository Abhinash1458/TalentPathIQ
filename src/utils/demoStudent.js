// Demo student switch for dev and QA, until sign-in (TPIQ-23) exists.
//
// The chosen student ID is kept in localStorage and sent to the API as an
// X-Demo-Student header on every /api/ request. The backend only honours it
// when DEMO_STUDENT_SWITCH is on (dev and QA), so in production it does nothing.

const STORAGE_KEY = "tpiq.demoStudentId";
export const DEMO_STUDENT_HEADER = "X-Demo-Student";

export function getDemoStudentId() {
  try {
    return window.localStorage.getItem(STORAGE_KEY) || "";
  } catch {
    return "";
  }
}

export function setDemoStudentId(studentId) {
  try {
    if (studentId) window.localStorage.setItem(STORAGE_KEY, studentId);
    else window.localStorage.removeItem(STORAGE_KEY);
  } catch {
    // Private mode or storage disabled: the switch just won't stick.
  }
}

function isApiRequest(url) {
  try {
    return new URL(url, window.location.href).pathname.startsWith("/api/");
  } catch {
    return false;
  }
}

// Wraps window.fetch once so existing and future API calls carry the header
// without each call site having to remember it.
export function installDemoStudentFetch() {
  if (window.__tpiqDemoFetch) return;
  window.__tpiqDemoFetch = true;

  const originalFetch = window.fetch.bind(window);
  window.fetch = (input, init = {}) => {
    const studentId = getDemoStudentId();
    const url = typeof input === "string" ? input : input?.url;
    if (!studentId || !isApiRequest(url)) return originalFetch(input, init);

    const headers = new Headers(
      init.headers || (input instanceof Request ? input.headers : undefined)
    );
    headers.set(DEMO_STUDENT_HEADER, studentId);
    return originalFetch(input, { ...init, headers });
  };
}
