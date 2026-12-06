import { useEffect, useState } from "react";
import { getDemoStudentId, setDemoStudentId } from "./utils/demoStudent";
import "./DemoStudentSwitcher.css";

// Floating "Acting as" picker. It renders only when the API lists demo
// students, which happens in dev and QA; production returns 404 and it stays hidden.
export default function DemoStudentSwitcher({ apiBaseUrl }) {
  const [students, setStudents] = useState([]);
  const [current, setCurrent] = useState("");
  const [open, setOpen] = useState(false);

  useEffect(() => {
    let cancelled = false;
    fetch(`${apiBaseUrl}/demo-students/`, { headers: { Accept: "application/json" } })
      .then((response) => (response.ok ? response.json() : null))
      .then((data) => {
        if (cancelled || !data?.students?.length) return;
        setStudents(data.students);
        setCurrent(data.current);
        // A stored ID the backend no longer recognises falls back to the default.
        if (getDemoStudentId() && getDemoStudentId() !== data.current) {
          setDemoStudentId("");
        }
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [apiBaseUrl]);

  if (!students.length) return null;

  const active = students.find((s) => s.studentId === current) || students[0];

  function choose(student) {
    setOpen(false);
    if (student.studentId === current) return;
    setDemoStudentId(student.isDefault ? "" : student.studentId);

    // Do not carry the previous student's deep link or catalogue pagination
    // into the newly selected student's session.
    try {
      window.sessionStorage.removeItem("tpiq-catalogue-page");
    } catch {
      // Route reset still works when session storage is unavailable.
    }

    window.history.replaceState(
      null,
      "",
      `${window.location.pathname}${window.location.search}#courses`
    );
    window.location.reload();
  }

  return (
    <div className="demo-switcher">
      {open && (
        <ul className="demo-switcher__menu" role="listbox" aria-label="Act as demo student">
          {students.map((student) => (
            <li key={student.studentId}>
              <button
                type="button"
                role="option"
                aria-selected={student.studentId === active.studentId}
                className="demo-switcher__option"
                onClick={() => choose(student)}
              >
                <span className="demo-switcher__name">{student.name}</span>
                <span className="demo-switcher__email">{student.email}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
      <button
        type="button"
        className="demo-switcher__toggle"
        aria-expanded={open}
        onClick={() => setOpen((value) => !value)}
        title="Dev/QA only: switch which demo student you are"
      >
        <span className="demo-switcher__label">Acting as</span>
        <span className="demo-switcher__name">{active.name}</span>
      </button>
    </div>
  );
}
