import React, { useEffect, useRef, useState } from "react";
import {
  FileArchive,
  X,
  Upload,
  MessageSquare,
  CheckCircle2,
  ClipboardList,
} from "lucide-react";

import "./Submission.css";

const MAX_SCORE = 10;

// Send the Django session cookie with every assignment request.
async function sessionFetch(url, options = {}) {
  const response = await fetch(url, {
    ...options,
    credentials: "include",
  });
  if (response.status === 401) {
    window.location.replace("/home.html");
    throw new Error("Your session has expired. Please log in again.");
  }
  return response;
}

async function verifySession(apiBaseUrl) {
  const response = await sessionFetch(`${apiBaseUrl}/me/`, { cache: "no-store" });
  if (!response.ok) throw new Error(`Session verification failed (${response.status}).`);
}

async function getCsrfToken(apiBaseUrl) {
  const response = await sessionFetch(`${apiBaseUrl}/csrf/`, {
    cache: "no-store",
    headers: { Accept: "application/json" },
  });
  if (!response.ok) throw new Error("Unable to obtain CSRF token.");
  const data = await response.json();
  if (!data.csrfToken) throw new Error("CSRF token is missing.");
  return data.csrfToken;
}


export const initialAssignments = [];

function getExtension(name) {
  return name.includes(".")
    ? name.split(".").pop().toLowerCase()
    : "";
}

function formatFileSize(bytes) {
  if (!bytes) return "0 KB";

  if (bytes >= 1024 * 1024) {
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  }

  return `${Math.max(1, Math.round(bytes / 1024))} KB`;
}

function formatAllowedTypes(types) {
  const upper = types.map((type) => type.toUpperCase());

  if (upper.length <= 1) return upper[0] || "";

  return `${upper.slice(0, -1).join(", ")} or ${upper[upper.length - 1]}`;
}

function getRuleMessage(assignment) {
  return `Only ${formatAllowedTypes(
    assignment.allowedTypes
  )} up to ${assignment.maxSizeMB} MB`;
}

function formatDue(dueAt) {
  const date = new Date(dueAt);

  const day = date.toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });

  const time = date.toLocaleTimeString("en-US", {
    hour: "numeric",
    minute: "2-digit",
    hour12: true,
  });

  return `${day}, ${time}`;
}

function formatToday() {
  return new Date().toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

function formatSubmittedDate(dateValue) {
  if (!dateValue) return formatToday();

  return new Date(dateValue).toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

function getStatus(assignment, now) {
  if (
    assignment.status === "Not submitted" &&
    assignment.dueAt &&
    now > new Date(assignment.dueAt).getTime()
  ) {
    return "Missed";
  }

  return assignment.status;
}

export function getDueCount(assignments, now = Date.now()) {
  return assignments.filter(
    (item) => getStatus(item, now) === "Not submitted"
  ).length;
}

function normalizeSubmission(submission, fallbackFile = null) {
  if (!submission || !submission.status) return null;

  const statusMap = {
    under_review: "Under review",
    graded: "Graded",
    "Under review": "Under review",
    Graded: "Graded",
  };

  return {
    status: statusMap[submission.status] || "Under review",
    fileName:
      submission.fileName ||
      submission.file_name ||
      fallbackFile?.name ||
      "",
    fileSize:
      Number(
        submission.fileSize ??
        submission.file_size ??
        fallbackFile?.size ??
        0
      ),
    submittedDate: formatSubmittedDate(
      submission.submittedDate ||
      submission.submitted_date ||
      submission.created_at
    ),
    submittedFileUrl: submission.file || "",
    score: submission.score == null ? null : Number(submission.score),
    feedback: submission.feedback || "",
  };
}

function Submission({
  onDueCountChange,
  courseId,
  apiBaseUrl = "/api",
}) {
  const [assignments, setAssignments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");

  const [ui, setUi] = useState({});
  const [draggingId, setDraggingId] = useState(null);
  const [modalId, setModalId] = useState(null);
  const [now, setNow] = useState(() => Date.now());

  const fileInputRefs = useRef({});

  // Load assignments from Django.
  const loadAssignments = async () => {
    if (!courseId) {
      setAssignments([]);
      setLoading(false);
      return;
    }

    setLoadError("");

    try {
      await verifySession(apiBaseUrl);
      const response = await sessionFetch(
        `${apiBaseUrl}/assignments/?courseId=${encodeURIComponent(courseId)}`,
        {
          headers: { Accept: "application/json" },
          cache: "no-store",
        }
      );

      if (!response.ok) {
        throw new Error(
          `Assignments could not be loaded (${response.status}).`
        );
      }

      const payload = await response.json();

      const records = Array.isArray(payload)
        ? payload
        : payload.results || [];

      const normalized = records.map((item) => {
        const submission = item.submission;
        const saved = normalizeSubmission(submission);

        return {
          ...item,

          allowedTypes:
            Array.isArray(item.allowedTypes) &&
            item.allowedTypes.length
              ? item.allowedTypes.map((type) =>
                  String(type).toLowerCase().replace(/^\./, "")
                )
              : ["pdf", "docx", "zip"],

          maxSizeMB: Number(item.maxSizeMB) || 50,

          status: saved?.status || "Not submitted",
          fileName: saved?.fileName || "",
          fileSize: saved?.fileSize || 0,
          submittedDate: saved?.submittedDate || null,
          submittedFileUrl: saved?.submittedFileUrl || "",
          score: saved?.score ?? null,
          feedback: saved?.feedback || "",
        };
      });

      setAssignments(normalized);
    } catch (error) {
      console.error("Assignment loading failed:", error);
      setLoadError(
        error.message || "Unable to load assignments."
      );
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    let cancelled = false;
    setAssignments([]);
    setUi({});
    setModalId(null);
    setDraggingId(null);

    async function load() {
      setLoading(true);
      setLoadError("");

      if (!courseId) {
        setAssignments([]);
        setLoading(false);
        return;
      }

      try {
        await verifySession(apiBaseUrl);
        const response = await sessionFetch(
          `${apiBaseUrl}/assignments/?courseId=${encodeURIComponent(courseId)}`,
          {
            headers: { Accept: "application/json" },
            cache: "no-store",
          }
        );

        if (!response.ok) {
          throw new Error(
            `Assignments could not be loaded (${response.status}).`
          );
        }

        const payload = await response.json();

        const records = Array.isArray(payload)
          ? payload
          : payload.results || [];

        const normalized = records.map((item) => {
          const saved = normalizeSubmission(item.submission);

          return {
            ...item,
            allowedTypes:
              Array.isArray(item.allowedTypes) &&
              item.allowedTypes.length
                ? item.allowedTypes.map((type) =>
                    String(type).toLowerCase().replace(/^\./, "")
                  )
                : ["pdf", "docx", "zip"],
            maxSizeMB: Number(item.maxSizeMB) || 50,
            status: saved?.status || "Not submitted",
            fileName: saved?.fileName || "",
            fileSize: saved?.fileSize || 0,
            submittedDate: saved?.submittedDate || null,
            submittedFileUrl: saved?.submittedFileUrl || "",
            score: saved?.score ?? null,
            feedback: saved?.feedback || "",
          };
        });

        if (!cancelled) {
          setAssignments(normalized);
        }
      } catch (error) {
        if (!cancelled) {
          setLoadError(
            error.message || "Unable to load assignments."
          );
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    load();

    return () => {
      cancelled = true;
    };
  }, [courseId, apiBaseUrl]);

  // Update missed assignment status every minute.
  useEffect(() => {
    const timer = window.setInterval(() => {
      setNow(Date.now());
    }, 60000);

    return () => window.clearInterval(timer);
  }, []);

  const dueCount = getDueCount(assignments, now);

  useEffect(() => {
    if (onDueCountChange) {
      onDueCountChange(dueCount);
    }
  }, [dueCount, onDueCountChange]);

  const patchUi = (id, updates) => {
    setUi((previous) => ({
      ...previous,
      [id]: {
        ...previous[id],
        ...updates,
      },
    }));
  };

  const updateAssignment = (id, updates) => {
    setAssignments((previous) =>
      previous.map((item) =>
        String(item.id) === String(id)
          ? { ...item, ...updates }
          : item
      )
    );
  };

  const openFilePicker = (id) => {
    fileInputRefs.current[id]?.click();
  };

  const clearInput = (id) => {
    const input = fileInputRefs.current[id];

    if (input) {
      input.value = "";
    }
  };

  // Apply a confirmed backend submission to the UI.
  const markAsSubmitted = (id, submission, fallbackFile) => {
    const saved = normalizeSubmission(submission, fallbackFile);

    if (!saved) return false;

    updateAssignment(id, {
      ...saved,
    });

    patchUi(id, {
      file: null,
      error: "",
      uploading: false,
      uploadFailed: false,
    });

    clearInput(id);

    return true;
  };

  // Check the database when the POST response is uncertain.
  const verifySubmission = async (assignment, fallbackFile) => {
    const response = await sessionFetch(
      `${apiBaseUrl}/assignments/?courseId=${encodeURIComponent(courseId)}`,
      {
        headers: { Accept: "application/json" },
        cache: "no-store",
      }
    );

    if (!response.ok) {
      throw new Error("Could not verify the submission.");
    }

    const payload = await response.json();

    const records = Array.isArray(payload)
      ? payload
      : payload.results || [];

    const savedAssignment = records.find(
      (item) => String(item.id) === String(assignment.id)
    );

    if (!savedAssignment?.submission) return false;
    const saved = normalizeSubmission(savedAssignment.submission);
    if (!saved || saved.fileName !== fallbackFile?.name ||
        saved.fileSize !== fallbackFile?.size) return false;

    return markAsSubmitted(
      assignment.id,
      savedAssignment.submission,
      fallbackFile
    );
  };

  // File validation.
  const processSelectedFile = (file, assignment) => {
    if (!file) return;

    const validType = assignment.allowedTypes.includes(
      getExtension(file.name)
    );

    const validSize =
      file.size <= assignment.maxSizeMB * 1024 * 1024;

    if (!validType || !validSize) {
      patchUi(assignment.id, {
        file: null,
        error: getRuleMessage(assignment),
        uploadFailed: false,
      });

      clearInput(assignment.id);
      return;
    }

    patchUi(assignment.id, {
      file,
      error: "",
      uploadFailed: false,
    });

    clearInput(assignment.id);
  };

  const handleFileChange = (event, assignment) => {
    processSelectedFile(
      event.target.files?.[0],
      assignment
    );
  };

  const removeSelectedFile = (assignment) => {
    patchUi(assignment.id, {
      file: null,
      error: "",
      uploadFailed: false,
    });

    clearInput(assignment.id);
  };

  // Drag and drop.
  const handleDragEnter = (event, assignment) => {
    event.preventDefault();
    setDraggingId(assignment.id);
  };

  const handleDragOver = (event) => {
    event.preventDefault();

    if (event.dataTransfer) {
      event.dataTransfer.dropEffect = "copy";
    }
  };

  const handleDragLeave = (event, assignment) => {
    event.preventDefault();

    if (!event.currentTarget.contains(event.relatedTarget)) {
      setDraggingId((current) =>
        current === assignment.id ? null : current
      );
    }
  };

  const handleDrop = (event, assignment) => {
    event.preventDefault();
    setDraggingId(null);

    const files = event.dataTransfer?.files;

    if (!files || files.length === 0) return;

    if (files.length > 1) {
      patchUi(assignment.id, {
        file: null,
        error: `Upload one file at a time. ${getRuleMessage(assignment)}`,
        uploadFailed: false,
      });

      return;
    }

    processSelectedFile(files[0], assignment);
  };

  // Submit assignment.
  const handleSubmit = async (assignment) => {
    const file = ui[assignment.id]?.file;

    if (!file || ui[assignment.id]?.uploading || getStatus(assignment, Date.now()) !== "Not submitted") return;

    patchUi(assignment.id, {
      uploading: true,
      uploadFailed: false,
      error: "",
    });

    try {
      const csrfToken = await getCsrfToken(apiBaseUrl);
      const formData = new FormData();

      formData.append("assignmentId", String(assignment.id));
      formData.append("file", file);

      const response = await sessionFetch(
        `${apiBaseUrl}/submissions/`,
        {
          method: "POST",
          headers: { Accept: "application/json", "X-CSRFToken": csrfToken },
          body: formData,
        }
      );

      const result = await response.json().catch(() => ({}));

      if (response.ok) {
        const saved = markAsSubmitted(
          assignment.id,
          result,
          file
        );

        if (saved) return;

        // If the POST response does not contain the expected
        // serializer fields, verify using the assignments API.
        const verified = await verifySubmission(
          assignment,
          file
        );

        if (verified) return;

        throw new Error(
          "Submission was accepted but could not be confirmed."
        );
      }

      // A duplicate response can happen if the first request
      // saved successfully but its response was interrupted.
      if (response.status === 409) {
        const verified = await verifySubmission(
          assignment,
          file
        );

        if (verified) return;
      }

      throw new Error(
        result.detail ||
          `Upload failed (${response.status}).`
      );
    } catch (error) {
      console.error("Submission upload error:", error);

      // Never assume a failed response means the file was not saved.
      try {
        const verified = await verifySubmission(
          assignment,
          file
        );

        if (verified) return;
      } catch (verificationError) {
        console.error(
          "Submission verification error:",
          verificationError
        );
      }

      patchUi(assignment.id, {
        uploading: false,
        uploadFailed: true,
        error: error.message || "Unable to upload assignment.",
      });
    }
  };

  const modalAssignment = assignments.find(
    (item) => String(item.id) === String(modalId)
  );

  // Loading state.
  if (loading) {
    return (
      <section className="cc-submission-container">
        <p>Loading assignments…</p>
      </section>
    );
  }

  // Error state.
  if (loadError) {
    return (
      <section className="cc-submission-container">
        <p role="alert">{loadError}</p>

        <button
          type="button"
          onClick={() => {
            setLoading(true);
            loadAssignments();
          }}
        >
          Try again
        </button>
      </section>
    );
  }

  // Empty state.
  if (assignments.length === 0) {
    return (
      <section className="cc-submission-container">
        <div className="cc-submission-empty">
          <ClipboardList size={30} />
          <h2>No assignments for this course yet</h2>
        </div>
      </section>
    );
  }

  return (
    <section className="cc-submission-container">
      {assignments.map((assignment) => {
        const status = getStatus(assignment, now);

        const isNotSubmitted = status === "Not submitted";
        const isMissed = status === "Missed";

        const canUpload = isNotSubmitted;

        const state = ui[assignment.id] || {};
        const selectedFile = state.file || null;

        const isDragging =
          draggingId === assignment.id;

        const rule = `${formatAllowedTypes(
          assignment.allowedTypes
        )} · max ${assignment.maxSizeMB} MB`;

        return (
          <article
            key={assignment.id}
            className={`cc-assignment-row ${
              canUpload ? "cc-assignment-row-upload" : ""
            }`}
          >
            {/* Assignment information */}
            <div className="cc-assignment-info">
              <h3>{assignment.title}</h3>

              {isNotSubmitted || isMissed ? (
                <p>
                  {assignment.dueAt ? (
                    <>
                      Due{" "}
                      <strong>
                        {formatDue(assignment.dueAt)}
                      </strong>
                    </>
                  ) : (
                    "No due date"
                  )}

                  {" · "}
                  {rule}
                </p>
              ) : (
                <p>
                  {status === "Graded"
                    ? "Reviewed"
                    : "Submitted"}{" "}
                  <strong>
                    {assignment.submittedDate}
                  </strong>
                  {" · "}
                  {assignment.fileName}
                </p>
              )}
            </div>

            {/* Upload section */}
            {canUpload && (
              <div
                className={`cc-assignment-upload ${
                  isDragging ? "cc-drag-active" : ""
                }`}
                onDragEnter={(event) =>
                  handleDragEnter(event, assignment)
                }
                onDragOver={handleDragOver}
                onDragLeave={(event) =>
                  handleDragLeave(event, assignment)
                }
                onDrop={(event) =>
                  handleDrop(event, assignment)
                }
              >
                <input
                  ref={(element) => {
                    fileInputRefs.current[assignment.id] =
                      element;
                  }}
                  type="file"
                  accept={assignment.allowedTypes
                    .map((type) => `.${type}`)
                    .join(",")}
                  hidden
                  onChange={(event) =>
                    handleFileChange(event, assignment)
                  }
                />

                {!selectedFile ? (
                  <button
                    type="button"
                    className="cc-upload-prompt"
                    onClick={() =>
                      openFilePicker(assignment.id)
                    }
                  >
                    <Upload size={18} />

                    {isDragging
                      ? "Drop your file here"
                      : "Choose a file or drag and drop"}
                  </button>
                ) : (
                  <div className="cc-selected-file">
                    <span className="cc-file-type">
                      {getExtension(
                        selectedFile.name
                      ).toUpperCase()}
                    </span>

                    <strong title={selectedFile.name}>
                      {selectedFile.name}
                    </strong>

                    <span className="cc-file-size">
                      · {formatFileSize(selectedFile.size)}
                    </span>

                    <button
                      type="button"
                      className="cc-replace-file"
                      onClick={() =>
                        openFilePicker(assignment.id)
                      }
                    >
                      Replace file
                    </button>

                    <button
                      type="button"
                      className="cc-remove-file"
                      onClick={() =>
                        removeSelectedFile(assignment)
                      }
                      title="Remove selected file"
                      aria-label="Remove selected file"
                    >
                      <X size={17} />
                    </button>
                  </div>
                )}

                {state.error && (
                  <p
                    className="cc-upload-error"
                    role="alert"
                  >
                    {state.error}
                  </p>
                )}

                {state.uploadFailed && (
                  <p
                    className="cc-upload-error"
                    role="alert"
                  >
                    Couldn't confirm your submission.
                    Please try again.

                    <button
                      type="button"
                      className="cc-upload-retry"
                      onClick={() =>
                        handleSubmit(assignment)
                      }
                    >
                      Try again
                    </button>
                  </p>
                )}

                {!state.error && !state.uploadFailed && (
                  <p className="cc-upload-hint">
                    Accepted:{" "}
                    {formatAllowedTypes(
                      assignment.allowedTypes
                    )}
                    . Max size: {assignment.maxSizeMB} MB.
                  </p>
                )}
              </div>
            )}

            {/* Status and actions */}
            <div className="cc-assignment-actions">
              <span
                className={`cc-assignment-status ${
                  isNotSubmitted
                    ? "status-not-submitted"
                    : isMissed
                      ? "status-missed"
                      : status === "Under review"
                        ? "status-review"
                        : "status-graded"
                }`}
              >
                {status === "Graded"
                  ? `Graded · ${assignment.score}/${MAX_SCORE}`
                  : status}
              </span>

              {(isNotSubmitted || isMissed) && (
                <button
                  type="button"
                  className="cc-submit-button"
                  disabled={
                    isMissed ||
                    !selectedFile ||
                    state.uploading
                  }
                  title={
                    isMissed
                      ? "The due date has passed"
                      : undefined
                  }
                  onClick={() =>
                    handleSubmit(assignment)
                  }
                >
                  {state.uploading
                    ? "Submitting…"
                    : "Submit"}
                </button>
              )}

              {status === "Under review" && (
                <button
                  type="button"
                  className="cc-view-button"
                  onClick={() =>
                    setModalId(assignment.id)
                  }
                >
                  View
                </button>
              )}

              {status === "Graded" && (
                <button
                  type="button"
                  className="cc-feedback-button"
                  onClick={() =>
                    setModalId(assignment.id)
                  }
                >
                  View feedback
                </button>
              )}
            </div>
          </article>
        );
      })}

      {/* Submission details modal */}
      {modalAssignment && (
        <div
          className="cc-submission-modal-overlay"
          onClick={() => setModalId(null)}
        >
          <div
            className="cc-submission-modal"
            role="dialog"
            aria-modal="true"
            onClick={(event) =>
              event.stopPropagation()
            }
          >
            <button
              type="button"
              className="cc-modal-close"
              onClick={() => setModalId(null)}
              aria-label="Close"
            >
              <X size={20} />
            </button>

            <div className="cc-modal-icon">
              {modalAssignment.status === "Graded" ? (
                <MessageSquare size={25} />
              ) : (
                <CheckCircle2 size={25} />
              )}
            </div>

            <h2>{modalAssignment.title}</h2>

            <p className="cc-modal-label">
              Submitted file
            </p>

            <div className="cc-modal-file">
              <FileArchive size={21} />

              {modalAssignment.submittedFileUrl ? (
                <a
                  href={modalAssignment.submittedFileUrl}
                  target="_blank"
                  rel="noreferrer"
                  className="cc-submitted-file-link"
                >
                  {modalAssignment.fileName}
                </a>
              ) : (
                <strong>
                  {modalAssignment.fileName}
                </strong>
              )}

              <span>
                {formatFileSize(
                  modalAssignment.fileSize
                )}
              </span>
            </div>

            <p className="cc-modal-label">
              Submitted on
            </p>

            <p>{modalAssignment.submittedDate}</p>

            {modalAssignment.status === "Graded" && (
              <>
                <div className="cc-feedback-score">
                  {modalAssignment.score}/{MAX_SCORE}
                </div>

                <p className="cc-modal-label">
                  Trainer comments
                </p>

                <div className="cc-feedback-comment">
                  {modalAssignment.feedback ||
                    "No comments were added."}
                </div>
              </>
            )}

            {modalAssignment.status === "Under review" && (
              <p className="cc-review-message">
                Your assignment has been submitted and is
                waiting for trainer review.
              </p>
            )}

            <button
              type="button"
              className="cc-modal-done"
              onClick={() => setModalId(null)}
            >
              Close
            </button>
          </div>
        </div>
      )}
    </section>
  );
}

export default Submission;