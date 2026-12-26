import { Plus, Trash2 } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { FILE_HINT, api, messageOf, type DocumentSummary, type User } from "../api";
import { FileButton } from "../components/FileButton";
import { Modal } from "../components/Modal";

type Filter = "all" | "owned" | "shared";

const EMPTY: Record<Filter, string> = {
  all: "No documents yet. Create one, or import a file to start from.",
  owned: "You have not created any documents yet.",
  shared: "Nobody has shared a document with you yet.",
};

export function DocumentList({ user, onSignOut }: { user: User; onSignOut: () => void }) {
  const navigate = useNavigate();
  const [documents, setDocuments] = useState<DocumentSummary[] | null>(null);
  const [filter, setFilter] = useState<Filter>("all");
  const [deleting, setDeleting] = useState<DocumentSummary | null>(null);
  const [busy, setBusy] = useState<"" | "create" | "import" | "delete">("");
  const [error, setError] = useState("");

  const load = useCallback(
    () => api.listDocuments().then(setDocuments, (e) => setError(messageOf(e))),
    [],
  );

  useEffect(() => {
    document.title = "Documents – Foolscap";
    void load();
    window.addEventListener("focus", load); // pick up documents shared in the meantime
    return () => window.removeEventListener("focus", load);
  }, [load]);

  async function run(kind: "create" | "import" | "delete", action: () => Promise<unknown>) {
    setBusy(kind);
    setError("");
    try {
      await action();
    } catch (e) {
      setError(messageOf(e));
    } finally {
      setBusy("");
    }
  }

  const create = () =>
    run("create", async () => navigate(`/documents/${(await api.createDocument()).id}`));

  const importFile = (file: File) =>
    run("import", async () => {
      const imported = await api.importAsDocument(file);
      navigate(`/documents/${imported.id}`, { state: { warnings: imported.warnings } });
    });

  const confirmDelete = (target: DocumentSummary) =>
    run("delete", async () => {
      setDeleting(null);
      await api.deleteDocument(target.id);
      await load();
    });

  const groups: Record<Filter, DocumentSummary[]> = {
    all: documents ?? [],
    owned: documents?.filter((d) => d.role === "owner") ?? [],
    shared: documents?.filter((d) => d.role !== "owner") ?? [],
  };
  const filters: [Filter, string][] = [
    ["all", "All"],
    ["owned", "Owned by me"],
    ["shared", "Shared with me"],
  ];

  return (
    <>
      <header className="bar">
        <span className="wordmark">Foolscap</span>
        <span className="account">
          <span>{user.name}</span>
          <button className="link-button" onClick={onSignOut}>
            Sign out
          </button>
        </span>
      </header>
      <main className="list-page">
        <div className="list-heading">
          <h1>Documents</h1>
          <div className="actions">
            <FileButton label="Import file" busy={busy === "import"} onFile={importFile} />
            <button className="button primary" disabled={busy === "create"} onClick={create}>
              <Plus size={17} aria-hidden /> New document
            </button>
          </div>
        </div>
        <p className="hint">You can import {FILE_HINT}.</p>
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        <div className="filters" role="group" aria-label="Show">
          {filters.map(([value, label]) => (
            <button key={value} aria-pressed={filter === value} onClick={() => setFilter(value)}>
              {label} <span className="count">{groups[value].length}</span>
            </button>
          ))}
        </div>
        {documents === null ? (
          !error && <p className="muted">Loading documents…</p>
        ) : groups[filter].length === 0 ? (
          <p className="empty">{EMPTY[filter]}</p>
        ) : (
          <ul className="documents">
            {groups[filter].map((item) => (
              <li key={item.id}>
                <Link to={`/documents/${item.id}`}>
                  <PageIcon shared={item.role !== "owner"} />
                  <span className="grow">
                    <strong>{item.title}</strong>
                    <span className="muted">{describeAccess(item)}</span>
                  </span>
                  <time dateTime={item.updated_at} className="muted">
                    {formatTime(item.updated_at)}
                  </time>
                </Link>
                {item.role === "owner" ? (
                  <button
                    className="icon-button"
                    aria-label={`Delete ${item.title}`}
                    title="Delete"
                    onClick={() => setDeleting(item)}
                  >
                    <Trash2 size={17} />
                  </button>
                ) : (
                  <span className="icon-button" aria-hidden />
                )}
              </li>
            ))}
          </ul>
        )}
      </main>
      {deleting && (
        <Modal title={`Delete “${deleting.title}”?`} onClose={() => setDeleting(null)}>
          <p>
            {deleting.shared_with_count > 0
              ? "It will be deleted for everyone who has access. This cannot be undone."
              : "This cannot be undone."}
          </p>
          <div className="modal-actions">
            <button className="button" onClick={() => setDeleting(null)}>
              Keep it
            </button>
            <button className="button destructive" onClick={() => confirmDelete(deleting)}>
              Delete
            </button>
          </div>
        </Modal>
      )}
    </>
  );
}

/** A page with a folded corner: blue for your own documents, yellow for shared ones. */
function PageIcon({ shared }: { shared: boolean }) {
  return (
    <svg className={shared ? "page-icon shared" : "page-icon own"} viewBox="0 0 24 30" aria-hidden>
      <path className="page" d="M1.5 1.5H12l10.5 10.5v16.5h-21z" />
      <path className="fold" d="M12 1.5V12h10.5z" />
    </svg>
  );
}

function describeAccess(item: DocumentSummary): string {
  if (item.role !== "owner") {
    return `Shared by ${item.owner.name}, you can ${item.role === "editor" ? "edit" : "view"}`;
  }
  const count = item.shared_with_count;
  if (count === 0) return "Owned by you, private";
  return `Owned by you, shared with ${count} ${count === 1 ? "person" : "people"}`;
}

function formatTime(iso: string): string {
  const date = new Date(iso);
  const isToday = date.toDateString() === new Date().toDateString();
  return isToday
    ? date.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" })
    : date.toLocaleDateString([], { day: "numeric", month: "short", year: "numeric" });
}
