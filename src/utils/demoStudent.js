// Legacy demo student switch for development and QA.
//
// Student identity is now managed through authenticated
// Django sessions.
//
// Existing exports are retained for compatibility.

const STORAGE_KEY = "tpiq.demoStudentId";

export const DEMO_STUDENT_HEADER = "X-Demo-Student";

// Remove previously stored demo student identity.
export function clearDemoStudentId() {
  try {
    window.localStorage.removeItem(STORAGE_KEY);
  } catch {
    // Browser storage may be unavailable.
  }
}

// Demo student selection is disabled.
export function getDemoStudentId() {
  clearDemoStudentId();
  return "";
}

// Prevent storing a conflicting student identity.
export function setDemoStudentId(_studentId) {
  clearDemoStudentId();
}

// Retained for backward compatibility.
// No longer modifies window.fetch or injects headers.
export function installDemoStudentFetch() {
  clearDemoStudentId();
}