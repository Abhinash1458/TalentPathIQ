import { useCallback, useEffect, useRef, useState } from "react";
import { Settings as SettingsIcon, MessageCircle } from "lucide-react";
import "./Discussion.css";

export default function Discussion({ courseId, apiBaseUrl = "/api" }) {
  const [groups, setGroups] = useState([]);
  const [groupsLoaded, setGroupsLoaded] = useState(false);
  const channelStorageKey = `talentpath-discussion-channel-${courseId}`;
  const [channel, setChannel] = useState(() => {
    try {
      return window.localStorage.getItem(`talentpath-discussion-channel-${courseId}`) || "class";
    } catch {
      return "class";
    }
  });
  const [groupPreview, setGroupPreview] = useState(null);
  const [posts, setPosts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [draft, setDraft] = useState("");
  const [attachment, setAttachment] = useState(null);
  const [attachmentError, setAttachmentError] = useState("");
  const [replyDrafts, setReplyDrafts] = useState({});
  const [expanded, setExpanded] = useState({});
  const [groupDialog, setGroupDialog] = useState(false);
  const [groupName, setGroupName] = useState("");
  const [groupDescription, setGroupDescription] = useState("");
  const [visibility, setVisibility] = useState("open");
  const [menuPost, setMenuPost] = useState(null);
  const postMenuRef = useRef(null);
  const [dragActive, setDragActive] = useState(false);
  const [editingPost, setEditingPost] = useState(null);
  const [editBody, setEditBody] = useState("");
  const [busy, setBusy] = useState(false);
  const [memberPickerOpen, setMemberPickerOpen] = useState(false);
  const [membersDialogOpen, setMembersDialogOpen] = useState(false);
  const [groupMembers, setGroupMembers] = useState([]);
  const [availableMembers, setAvailableMembers] = useState([]);
  const [selectedMembers, setSelectedMembers] = useState([]);
  const [timestampNow, setTimestampNow] = useState(() => Date.now());

  useEffect(() => {
    const refreshTimestamp = () => setTimestampNow(Date.now());
    const timer = window.setInterval(refreshTimestamp, 10000);
    window.addEventListener("focus", refreshTimestamp);
    document.addEventListener("visibilitychange", refreshTimestamp);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener("focus", refreshTimestamp);
      document.removeEventListener("visibilitychange", refreshTimestamp);
    };
  }, []);

  function formatDiscussionTimestamp(value) {
    if (!value) return "";
    const createdAt = new Date(value);
    if (Number.isNaN(createdAt.getTime())) return "";
    const elapsedMs = timestampNow - createdAt.getTime();
    const dateLabel = createdAt.toLocaleDateString("en-IN", {
      weekday: "short", day: "numeric", month: "short", year: "numeric",
    });
    if (elapsedMs < 60 * 1000) return `Just now · ${dateLabel}`;
    if (elapsedMs < 60 * 60 * 1000) {
      const minutes = Math.max(1, Math.floor(elapsedMs / (60 * 1000)));
      return `${minutes} ${minutes === 1 ? "minute" : "minutes"} ago · ${dateLabel}`;
    }
    return createdAt.toLocaleString("en-IN", {
      weekday: "short", day: "numeric", month: "short", year: "numeric",
      hour: "numeric", minute: "2-digit",
    });
  }

  const request = useCallback(async (path, options = {}) => {
    const method = (options.method || "GET").toUpperCase();
    const headers = new Headers(options.headers || {});
    headers.set("Accept", "application/json");
    if (options.body instanceof FormData) headers.delete("Content-Type");
    else if (options.body) headers.set("Content-Type", "application/json");

    async function checkSession(response) {
      if (response.status !== 401 && response.status !== 403) return;
      const session = await fetch(`${apiBaseUrl}/me/`, {
        credentials: "include", cache: "no-store", headers: { Accept: "application/json" },
      });
      if (session.status === 401 || session.status === 403) {
        window.location.replace("/home.html");
        throw new Error("Your session has expired. Please sign in again.");
      }
    }

    if (!["GET", "HEAD", "OPTIONS"].includes(method)) {
      const csrfResponse = await fetch(`${apiBaseUrl}/csrf/`, {
        credentials: "include", cache: "no-store", headers: { Accept: "application/json" },
      });
      await checkSession(csrfResponse);
      if (!csrfResponse.ok) throw new Error("Unable to retrieve CSRF token.");
      const csrf = await csrfResponse.json();
      if (!csrf.csrfToken) throw new Error("CSRF token is missing.");
      headers.set("X-CSRFToken", csrf.csrfToken);
    }

    const response = await fetch(`${apiBaseUrl}${path}`, {
      ...options, method, credentials: "include", cache: "no-store", headers,
    });
    await checkSession(response);
    if (response.status === 204) return null;
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.detail || `Request failed (${response.status})`);
    return data;
  }, [apiBaseUrl]);

  const loadGroups = useCallback(async () => {
    const data = await request(`/courses/${courseId}/discussion/groups`);
    setGroups(data.results || []);
    setGroupsLoaded(true);
  }, [courseId, request]);

  const loadPosts = useCallback(async () => {
    setLoading(true);
    try {
      const data = await request(`/courses/${courseId}/discussion/posts?channel=${encodeURIComponent(channel)}`);
      setPosts(data.results || []);
      setError("");
    } catch (err) {
      setError(err.message);
      setPosts([]);
    } finally {
      setLoading(false);
    }
  }, [channel, courseId, request]);

  useEffect(() => {
    if (menuPost === null) return undefined;
    function handleOutsidePointer(event) {
      if (postMenuRef.current && !postMenuRef.current.contains(event.target)) setMenuPost(null);
    }
    function handleEscape(event) {
      if (event.key === "Escape") setMenuPost(null);
    }
    document.addEventListener("pointerdown", handleOutsidePointer);
    document.addEventListener("keydown", handleEscape);
    return () => {
      document.removeEventListener("pointerdown", handleOutsidePointer);
      document.removeEventListener("keydown", handleEscape);
    };
  }, [menuPost]);

  useEffect(() => {
    try { window.localStorage.setItem(channelStorageKey, channel); } catch { /* Storage is optional. */ }
  }, [channel, channelStorageKey]);

  useEffect(() => { loadGroups().catch((err) => setError(err.message)); }, [loadGroups]);

  useEffect(() => {
    if (channel === "class" || !groupsLoaded) return;
    const groupId = Number(channel.replace("group:", ""));
    const savedGroupExists = groups.some((group) => group.id === groupId && group.isMember);
    if (!savedGroupExists) setChannel("class");
  }, [channel, groups, groupsLoaded]);

  useEffect(() => {
    loadPosts();
    const timer = window.setInterval(loadPosts, 30000);
    return () => window.clearInterval(timer);
  }, [loadPosts]);

  const MAX_DISCUSSION_FILE_SIZE = 10 * 1024 * 1024;
  const ALLOWED_DISCUSSION_FILE_TYPES = ["pdf", "png", "jpg", "jpeg", "zip"];

  function validateAndSetAttachment(file) {
    setAttachmentError("");
    if (!file) return;
    const extension = file.name.includes(".") ? file.name.split(".").pop().toLowerCase() : "";
    if (!ALLOWED_DISCUSSION_FILE_TYPES.includes(extension)) {
      setAttachment(null);
      setAttachmentError("Only PDF, PNG, JPG or ZIP files are allowed.");
      return;
    }
    if (file.size > MAX_DISCUSSION_FILE_SIZE) {
      setAttachment(null);
      setAttachmentError("File too large. Max 10 MB.");
      return;
    }
    setAttachment(file);
  }

  function handleAttachmentChange(event) {
    const file = event.target.files?.[0] || null;
    event.target.value = "";
    validateAndSetAttachment(file);
  }

  function handleComposerDragOver(event) {
    event.preventDefault();
    event.stopPropagation();
    if (event.dataTransfer) event.dataTransfer.dropEffect = "copy";
    setDragActive(true);
  }

  function handleComposerDragLeave(event) {
    event.preventDefault();
    event.stopPropagation();
    if (!event.currentTarget.contains(event.relatedTarget)) setDragActive(false);
  }

  function handleComposerDrop(event) {
    event.preventDefault();
    event.stopPropagation();
    setDragActive(false);
    const files = Array.from(event.dataTransfer?.files || []);
    if (!files.length) return;
    if (files.length > 1) {
      setAttachment(null);
      setAttachmentError("Attach one file at a time.");
      return;
    }
    validateAndSetAttachment(files[0]);
  }

  function formatAttachmentSize(bytes) {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  }

  function removeAttachment() {
    setAttachment(null);
    setAttachmentError("");
  }

  async function submitPost(parentId = null) {
    const text = parentId ? replyDrafts[parentId] || "" : draft;
    if (busy || (!text.trim() && (parentId || !attachment))) return;
    setBusy(true);
    try {
      const body = new FormData();
      body.append("channel", channel);
      body.append("body", text);
      if (parentId) body.append("parentId", String(parentId));
      if (!parentId && attachment) body.append("attachment", attachment);
      await request(`/courses/${courseId}/discussion/posts`, { method: "POST", body });
      if (parentId) setReplyDrafts((current) => ({ ...current, [parentId]: "" }));
      else { setDraft(""); setAttachment(null); setAttachmentError(""); }
      await loadPosts();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function createGroup(event) {
    event.preventDefault();
    setBusy(true);
    try {
      const group = await request(`/courses/${courseId}/discussion/groups`, {
        method: "POST",
        body: JSON.stringify({ name: groupName, description: groupDescription, visibility }),
      });
      setGroups((current) => [...current, group].sort((a, b) => a.name.localeCompare(b.name)));
      setChannel(`group:${group.id}`);
      setGroupDialog(false);
      setGroupName("");
      setGroupDescription("");
      setError("");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function groupAction(group, action) {
    try {
      await request(`/discussion/groups/${group.id}/${action}`, { method: "POST", body: JSON.stringify({}) });
      await loadGroups();
      if (action === "join") setChannel(`group:${group.id}`);
      if (action === "leave" && channel === `group:${group.id}`) setChannel("class");
      return true;
    } catch (err) {
      setError(err.message);
      return false;
    }
  }

  async function openGroupSettings(group) {
    const choice = window.prompt(`Settings for "${group.name}"\nEnter R to rename or D to delete this group.`, "R");
    if (choice === null) return;
    if (choice.trim().toLowerCase() === "r") {
      const name = window.prompt("Enter the new group name:", group.name);
      if (name === null) return;
      try {
        await request(`/discussion/groups/${group.id}`, {
          method: "PATCH",
          body: JSON.stringify({ name: name.trim(), description: group.description, visibility: group.visibility }),
        });
        await loadGroups();
      } catch (err) { setError(err.message); }
      return;
    }
    if (choice.trim().toLowerCase() === "d") {
      if (!window.confirm(`Delete "${group.name}" and all its posts? This cannot be undone.`)) return;
      try {
        await request(`/discussion/groups/${group.id}`, { method: "DELETE" });
        setChannel("class");
        await loadGroups();
        await loadPosts();
      } catch (err) { setError(err.message); }
      return;
    }
    setError("Choose R to rename or D to delete the group.");
  }

  async function managePost(post, action, body) {
    try {
      const path = action === "edit" || action === "delete"
        ? `/discussion/posts/${post.id}`
        : `/discussion/posts/${post.id}${action ? `/${action}` : ""}`;
      await request(path, {
        method: action === "edit" ? "PATCH" : action === "delete" ? "DELETE" : "POST",
        ...(action === "edit" ? { body: JSON.stringify({ body }) } : { body: JSON.stringify({}) }),
      });
      setMenuPost(null);
      setEditingPost(null);
      await loadPosts();
    } catch (err) { setError(err.message); }
  }

  const activeGroup = groups.find((group) => channel === `group:${group.id}`);
  const myGroups = groups.filter((group) => group.isMember);
  const otherGroups = groups.filter((group) => !group.isMember && group.visibility === "open");

  return (
    <section className="discussion-layout">
      <aside className="discussion-channels">
        <div className="discussion-label">CHANNELS</div>
        <button className={`discussion-channel ${channel === "class" ? "active" : ""}`} onClick={() => setChannel("class")}>
          <span># Class feed</span><small>{posts.length ? "" : ""}</small>
        </button>

        <div className="discussion-label group-label">MY GROUPS</div>
        {myGroups.map((group) => (
          <button
            key={group.id}
            type="button"
            className={`discussion-channel ${channel === `group:${group.id}` ? "active" : ""}`}
            onClick={() => setChannel(`group:${group.id}`)}
          >
            <span># {group.name}</span>
            <small>{group.memberCount} {group.memberCount === 1 ? "member" : "members"}</small>
          </button>
        ))}

        <div className="discussion-label group-label">OTHER GROUPS</div>
        {otherGroups.map((group) => (
          <div className="discussion-other-group" key={group.id}>
            <button
              type="button"
              className="discussion-other-group-name"
              onClick={() => setGroupPreview(group)}
              title={`View ${group.name}`}
            >
              <span aria-hidden="true">#</span>
              <span className="discussion-group-name-text">{group.name}</span>
            </button>
            <button type="button" onClick={() => setGroupPreview(group)}>Join</button>
          </div>
        ))}
        {groups.length === 0 && <p className="discussion-muted">No groups yet.</p>}
        <button className="discussion-new-group" onClick={() => { setError(""); setGroupDialog(true); }}>+ New group</button>
      </aside>

      <div className="discussion-feed">
        {activeGroup && (
          <header className="discussion-group-header">
            <div>
              <h3># {activeGroup.name}</h3>
              <p>{activeGroup.visibility === "open" ? "Open group" : "Invite-only group"} · {activeGroup.memberCount} members{activeGroup.description ? ` · ${activeGroup.description}` : ""}</p>
            </div>
            <div className="discussion-group-actions">
              <button onClick={async () => {
                try {
                  const data = await request(`/discussion/groups/${activeGroup.id}/members`);
                  setGroupMembers(data.results || []);
                  setMembersDialogOpen(true);
                } catch (err) { setError(err.message); }
              }}>Members</button>
              {activeGroup.isOwner && <button className="discussion-settings-button" onClick={() => openGroupSettings(activeGroup)}><SettingsIcon size={14} strokeWidth={1.9} aria-hidden="true" /> Settings</button>}
              <button className="danger" title={activeGroup.isOwner ? "The group owner cannot leave. Delete the group from Settings instead." : "Leave group"} onClick={() => {
                if (activeGroup.isOwner) setError("The group owner cannot leave. Delete the group from Settings instead.");
                else if (window.confirm("Leave this group?")) groupAction(activeGroup, "leave");
              }}>Leave group</button>
            </div>
          </header>
        )}

        <div className={`discussion-composer ${dragActive ? "discussion-composer-drag-active" : ""}`} onDragEnter={handleComposerDragOver} onDragOver={handleComposerDragOver} onDragLeave={handleComposerDragLeave} onDrop={handleComposerDrop}>
          {dragActive && <div className="discussion-drop-hint">Drop your file here</div>}
          <textarea value={draft} onChange={(event) => setDraft(event.target.value)} placeholder="Ask a question or share something with the class..." maxLength={2000} aria-label="Write a discussion post" />
          {attachment && (
            <div className="discussion-selected-file">
              <span className={`discussion-file-type discussion-file-${attachment.name.split(".").pop().toLowerCase()}`}>
                {attachment.name.split(".").pop().toUpperCase() === "JPEG" ? "JPG" : attachment.name.split(".").pop().toUpperCase()}
              </span>
              <span className="discussion-file-name" title={attachment.name}>{attachment.name}</span>
              <span className="discussion-file-size">· {formatAttachmentSize(attachment.size)}</span>
              <button type="button" className="discussion-file-remove" onClick={removeAttachment} aria-label="Remove attachment" title="Remove file">×</button>
            </div>
          )}
          <div className="discussion-composer-footer">
            <label className="discussion-attach" aria-label="Attach file (PDF, PNG, JPG, ZIP · max 10 MB)">
              <span className="discussion-attach-icon" aria-hidden="true" contentEditable={false} tabIndex={-1}>♧</span>
              <span className="discussion-attach-text" aria-hidden="true" contentEditable={false} tabIndex={-1}>Attach file (PDF, PNG, JPG, ZIP · max 10 MB)</span>
              <input type="file" accept=".pdf,.png,.jpg,.jpeg,.zip,application/pdf,image/png,image/jpeg,application/zip" onChange={handleAttachmentChange} />
            </label>
            <button disabled={busy || (!draft.trim() && !attachment)} onClick={() => submitPost()}>{busy ? "Posting…" : "Post"}</button>
          </div>
          {(draft.length >= 1800 || attachmentError) && (
            <div className="discussion-composer-feedback">
              {draft.length >= 1800 && <span className="discussion-character-count">Counter appears near the limit: <strong>{draft.length} / 2000</strong></span>}
              {attachmentError && <span className="discussion-validation-message">{attachmentError}</span>}
            </div>
          )}
        </div>

        {error && <div className="discussion-error" role="alert">{error}</div>}
        {loading ? <p className="discussion-empty">Loading discussion…</p> : posts.length === 0 ? (
          <div className="discussion-empty discussion-empty-enhanced">
            <span className="discussion-empty-chat-icon"><MessageCircle size={29} strokeWidth={1.7} fill="#cbb7f0" aria-hidden="true" /></span>
            <strong>No posts yet. Start the conversation!</strong>
            <span>Ask a question about the course or share something useful.</span>
          </div>
        ) : posts.map((post) => (
          <article className={`discussion-post ${post.status === "active" && post.pinned ? "pinned" : ""}`} key={post.id}>
            <div className="discussion-post-top">
              <div className="discussion-avatar">{(post.authorName || "S").slice(0, 2).toUpperCase()}</div>
              <div className="discussion-post-content">
                <div className="discussion-author">
                  <strong>{post.authorName}</strong>
                  {post.authorRole === "trainer" && <span className="discussion-trainer">Trainer</span>}
                  <small>{formatDiscussionTimestamp(post.createdAt)}{post.edited && " · edited"}</small>
                </div>
                {post.pinned && <div className="discussion-pin">📌 Pinned</div>}
                {post.status === "active" && post.attachmentUrl && (
                  <a className="discussion-attachment-link" href={new URL(post.attachmentUrl, window.location.origin).href} target="_blank" rel="noopener noreferrer" aria-label={`Open attachment ${post.attachmentName || ""} in a new tab`}>
                    <span aria-hidden="true">📎</span><span>{post.attachmentName || "Open attachment"}</span><small>Open in new tab</small>
                  </a>
                )}
                {post.status === "active" && !post.attachmentUrl && post.attachmentUnavailable && (
                  <div className="discussion-attachment-link discussion-attachment-missing" role="note">
                    <span aria-hidden="true">📎</span><span>{post.attachmentName || "Attachment"}</span>
                    <small>No longer available. Please upload it again.</small>
                  </div>
                )}
                {editingPost === post.id ? (
                  <div className="discussion-edit">
                    <textarea value={editBody} onChange={(e) => setEditBody(e.target.value)} />
                    <button onClick={() => managePost(post, "edit", editBody)}>Save</button>
                    <button className="secondary" onClick={() => setEditingPost(null)}>Cancel</button>
                  </div>
                ) : <p className={post.status !== "active" ? "discussion-placeholder" : ""}>{post.body}</p>}
                {post.status === "active" && (
                  <div className="discussion-thread-actions">
                    <button onClick={() => setExpanded((s) => ({ ...s, [post.id]: !s[post.id] }))}>{post.replyCount} {post.replyCount === 1 ? "reply" : "replies"}</button>
                    <button onClick={() => setExpanded((s) => ({ ...s, [post.id]: true }))}>Reply</button>
                  </div>
                )}
                {post.status !== "active" && (post.replies || []).length > 0 && (
                  <div className="discussion-replies discussion-preserved-replies">
                    {(post.replies || []).map((reply) => <div className="discussion-reply" key={reply.id}><strong>{reply.authorName}</strong><small>{formatDiscussionTimestamp(reply.createdAt)}</small><p>{reply.body}</p></div>)}
                  </div>
                )}
                {expanded[post.id] && post.status === "active" && (
                  <div className="discussion-replies">
                    {(post.replies || []).map((reply) => <div className="discussion-reply" key={reply.id}><strong>{reply.authorName}</strong><small>{formatDiscussionTimestamp(reply.createdAt)}</small><p>{reply.body}</p></div>)}
                    <div className="discussion-reply-compose">
                      <input value={replyDrafts[post.id] || ""} onChange={(e) => setReplyDrafts((s) => ({ ...s, [post.id]: e.target.value }))} placeholder="Write a reply..." />
                      <button disabled={busy || !(replyDrafts[post.id] || "").trim()} onClick={() => submitPost(post.id)}>Reply</button>
                    </div>
                  </div>
                )}
              </div>
              {post.status === "active" && (post.isAuthor || post.canModerate) && (
                <div className="discussion-post-menu-wrap" ref={menuPost === post.id ? postMenuRef : null}>
                  <button className="discussion-dots" aria-label="Post options" aria-expanded={menuPost === post.id} onClick={() => setMenuPost(menuPost === post.id ? null : post.id)}>···</button>
                  {menuPost === post.id && (
                    <div className="discussion-menu">
                      {post.isAuthor && <><button onClick={() => { setEditingPost(post.id); setEditBody(post.body); setMenuPost(null); }}>Edit</button><button className="danger" onClick={() => managePost(post, "delete")}>Delete</button></>}
                      {post.canModerate && <><button onClick={() => managePost(post, "pin")}>{post.pinned ? "Unpin" : "Pin to top"}</button><button className="danger" onClick={() => managePost(post, "remove")}>Remove post</button></>}
                    </div>
                  )}
                </div>
              )}
            </div>
          </article>
        ))}
      </div>

      {membersDialogOpen && (
        <div className="discussion-modal-backdrop" onMouseDown={(e) => { if (e.target === e.currentTarget) setMembersDialogOpen(false); }}>
          <section className="discussion-modal">
            <h2>Group members</h2>
            <p>{groupMembers.length} {groupMembers.length === 1 ? "member" : "members"} in {activeGroup?.name || "this group"}.</p>
            {groupMembers.length ? groupMembers.map((member) => (
              <div className="discussion-member-option" key={member.studentId}><span>{member.studentId}</span><small>{member.role === "owner" ? "Owner" : "Member"}</small></div>
            )) : <p className="discussion-empty">No members yet.</p>}
            <div className="discussion-modal-actions">
              <button className="secondary" onClick={() => setMembersDialogOpen(false)}>Close</button>
              {activeGroup?.isOwner && <button onClick={async () => {
                setMembersDialogOpen(false);
                try {
                  const data = await request(`/discussion/groups/${activeGroup.id}/members?available=1`);
                  setAvailableMembers(data.results || []);
                  setSelectedMembers([]);
                  setMemberPickerOpen(true);
                } catch (err) { setError(err.message); }
              }}>Add members</button>}
            </div>
          </section>
        </div>
      )}

      {memberPickerOpen && (
        <div className="discussion-modal-backdrop" onMouseDown={(e) => { if (e.target === e.currentTarget) setMemberPickerOpen(false); }}>
          <section className="discussion-modal">
            <h2>Add group members</h2><p>Choose classmates who are enrolled in this course.</p>
            {availableMembers.length ? availableMembers.map((member) => (
              <label className="discussion-member-option" key={member.studentId}>
                <input type="checkbox" checked={selectedMembers.includes(member.studentId)} onChange={(e) => setSelectedMembers((current) => e.target.checked ? [...current, member.studentId] : current.filter((id) => id !== member.studentId))} />
                {member.studentId}
              </label>
            )) : <p className="discussion-empty">No other enrolled classmates are available to invite.</p>}
            <div className="discussion-modal-actions">
              <button className="secondary" onClick={() => setMemberPickerOpen(false)}>Cancel</button>
              <button disabled={busy || !selectedMembers.length} onClick={async () => {
                setBusy(true);
                try {
                  await request(`/discussion/groups/${activeGroup.id}/members`, { method: "POST", body: JSON.stringify({ studentIds: selectedMembers }) });
                  setMemberPickerOpen(false);
                  await loadGroups();
                } catch (err) { setError(err.message); }
                finally { setBusy(false); }
              }}>Add selected</button>
            </div>
          </section>
        </div>
      )}

      {groupPreview && (
        <div className="discussion-modal-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget) setGroupPreview(null); }}>
          <section className="discussion-modal discussion-group-preview" role="dialog" aria-modal="true" aria-labelledby="discussion-group-preview-title">
            <div className="discussion-preview-kicker">COURSE DISCUSSION GROUP</div>
            <h2 id="discussion-group-preview-title"># {groupPreview.name}</h2>
            <p>{groupPreview.description || "Connect with classmates and discuss this course topic."}</p>
            <div className="discussion-preview-meta"><span>{groupPreview.memberCount} {groupPreview.memberCount === 1 ? "member" : "members"}</span><span>Open group</span></div>
            <div className="discussion-modal-actions">
              <button type="button" className="secondary" onClick={() => setGroupPreview(null)}>Cancel</button>
              <button type="button" disabled={busy} onClick={async () => {
                const joined = await groupAction(groupPreview, "join");
                if (joined) setGroupPreview(null);
              }}>Join group</button>
            </div>
          </section>
        </div>
      )}

      {groupDialog && (
        <div className="discussion-modal-backdrop" onMouseDown={(e) => { if (e.target === e.currentTarget) setGroupDialog(false); }}>
          <form className="discussion-modal" onSubmit={createGroup}>
            <h2>Create a discussion group</h2>
            <p>Groups belong to this course. Anyone enrolled can find and join an open group.</p>
            <label>Group name <b>*</b><input autoFocus minLength={3} maxLength={50} value={groupName} onChange={(e) => setGroupName(e.target.value)} required /></label>
            <small>3–50 characters, unique within this course <span>{groupName.length}/50</span></small>
            <label>Description (optional)<textarea maxLength={200} value={groupDescription} onChange={(e) => setGroupDescription(e.target.value)} /></label>
            <small>{groupDescription.length}/200</small>
            <fieldset>
              <legend>Who can join</legend>
              <label><input type="radio" checked={visibility === "open"} onChange={() => setVisibility("open")} /> Open — anyone enrolled</label>
              <label><input type="radio" checked={visibility === "invite_only"} onChange={() => setVisibility("invite_only")} /> Invite only</label>
            </fieldset>
            <div className="discussion-modal-actions">
              <button type="button" className="secondary" onClick={() => setGroupDialog(false)}>Cancel</button>
              <button disabled={busy || groupName.trim().length < 3}>Create group</button>
            </div>
            {error && <div className="discussion-error">{error}</div>}
          </form>
        </div>
      )}
    </section>
  );
}
