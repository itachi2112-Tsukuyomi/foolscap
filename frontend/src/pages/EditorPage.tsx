import Placeholder from "@tiptap/extension-placeholder";
import { EditorContent, useEditor, type JSONContent } from "@tiptap/react";
import StarterKit from "@tiptap/starter-kit";
import { ArrowLeft, UserPlus } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useBlocker, useLocation, useNavigate } from "react-router-dom";
import { ApiError, api, messageOf, type FullDocument } from "../api";
import { Autosaver, type SaveState } from "../autosaver";
import { FileButton } from "../components/FileButton";
import { ShareDialog } from "../components/ShareDialog";
import { Toolbar } from "../components/Toolbar";

const REFRESH_MS = 10_000;

const extensions = [
  StarterKit.configure({
    heading: { levels: [1, 2, 3] },
    // Would add a paragraph after a closing list at the first click, and so save
    // the document although nobody typed anything.
    trailingNode: false,
    // The same rule as the server, so a pasted link can never make a save fail.
    link: { openOnClick: false, isAllowedUri: (uri) => /^(https?:\/\/|mailto:)/i.test(uri) },
  }),
  Placeholder.configure({ placeholder: "Start writing…" }),
];

export function EditorPage({ id }: { id: string }) {
  const [document, setDocument] = useState<FullDocument | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    api.getDocument(id).then(
      (loaded) => active && setDocument(loaded),
      (e) => active && setError(messageOf(e)),
    );
    return () => {
      active = false;
    };
  }, [id]);

  if (error) return <AccessEnded message={error} />;
  if (!document) return <p className="page-message">Opening document…</p>;
  return <DocumentEditor initial={document} />;
}

function AccessEnded({ message }: { message: string }) {
  return (
    <div className="page-message">
      <p>{message}</p>
      <Link className="button" to="/">
        Back to documents
      </Link>
    </div>
  );
}

function DocumentEditor({ initial }: { initial: FullDocument }) {
  const navigate = useNavigate();
  const location = useLocation();
  const [info, setInfo] = useState(initial);
  const [title, setTitle] = useState(initial.title);
  const [save, setSave] = useState<{ state: SaveState; message?: string }>({ state: "saved" });
  const [sharing, setSharing] = useState(false);
  const [importing, setImporting] = useState(false);
  const [gone, setGone] = useState("");
  const [signedOut, setSignedOut] = useState(false);
  const [notice, setNotice] = useState<string>(
    () => (location.state as { warnings?: string[] } | null)?.warnings?.join(" ") ?? "",
  );
  const titleInput = useRef<HTMLInputElement>(null);

  const [saver] = useState(
    () =>
      new Autosaver<JSONContent>({
        revision: initial.revision,
        save: (content, base) => api.saveContent(initial.id, content, base),
        onState: (state, message) => setSave({ state, message }),
      }),
  );

  const canEdit = info.role !== "viewer";
  const editor = useEditor({
    extensions,
    content: initial.content,
    editable: canEdit,
    editorProps: { attributes: { "aria-label": "Document text", role: "textbox" } },
    onUpdate: ({ editor }) => saver.change(editor.getJSON()),
  });

  /** Replaces what is on screen with the server's version. */
  const showVersion = useCallback(
    (latest: FullDocument) => {
      const { from, to } = editor.state.selection;
      editor
        .chain()
        .setMeta("addToHistory", false) // Undo must not bring back an older version
        .setContent(latest.content, { emitUpdate: false })
        .run();
      const end = editor.state.doc.content.size;
      editor.commands.setTextSelection({ from: Math.min(from, end), to: Math.min(to, end) });
      saver.reset(latest.revision);
    },
    [editor, saver],
  );

  const applyInfo = useCallback(
    (latest: FullDocument) => {
      setInfo(latest);
      editor.setEditable(latest.role !== "viewer", false);
      if (window.document.activeElement !== titleInput.current) setTitle(latest.title);
    },
    [editor],
  );

  // Look for other people's changes, but only while there is nothing unsaved here.
  useEffect(() => {
    async function refresh() {
      if (window.document.hidden || saver.state !== "saved") return;
      try {
        const latest = await api.getDocument(initial.id);
        setSignedOut(false);
        if (saver.state !== "saved") return; // typing started while we were asking
        applyInfo(latest);
        if (latest.revision > saver.revision) showVersion(latest);
      } catch (e) {
        if (e instanceof ApiError && e.status === 404) setGone(e.message);
        if (e instanceof ApiError && e.status === 401) setSignedOut(true);
      }
    }
    const timer = setInterval(refresh, REFRESH_MS);
    window.addEventListener("focus", refresh);
    return () => {
      clearInterval(timer);
      window.removeEventListener("focus", refresh);
    };
  }, [initial.id, saver, applyInfo, showVersion]);

  // Save on the way out, and warn if the tab closes before that has finished.
  useEffect(() => {
    const warn = (event: BeforeUnloadEvent) => {
      if (saver.state !== "saved") {
        void saver.flush();
        event.preventDefault();
      }
    };
    window.addEventListener("beforeunload", warn);
    return () => {
      window.removeEventListener("beforeunload", warn);
      void saver.flush();
    };
  }, [saver]);

  // The same for every way of leaving inside the app, the browser's Back included.
  const blocker = useBlocker(() => saver.state !== "saved");
  useEffect(() => {
    if (blocker.state !== "blocked") return;
    let active = true;
    void saver.flush().then(() => {
      if (!active) return;
      if (saver.state === "saved" || confirm("Your last changes are not saved. Leave anyway?")) {
        blocker.proceed();
      } else {
        blocker.reset();
      }
    });
    return () => {
      active = false;
    };
  }, [blocker, saver]);

  useEffect(() => {
    window.document.title = `${info.title} – Foolscap`;
  }, [info.title]);

  async function rename() {
    const next = title.trim();
    if (!next || next === info.title) return setTitle(info.title);
    try {
      const renamed = await api.rename(info.id, next);
      setInfo((current) => ({ ...current, title: renamed.title }));
      setTitle(renamed.title);
    } catch (e) {
      setTitle(info.title);
      setNotice(`The name was not changed. ${messageOf(e)}`);
    }
  }

  async function insertFile(file: File) {
    setImporting(true);
    setNotice("");
    try {
      const { content, warnings } = await api.convertFile(file);
      editor.chain().focus().insertContent(content.content ?? []).run();
      setNotice(warnings.join(" "));
    } catch (e) {
      setNotice(messageOf(e));
    } finally {
      setImporting(false);
    }
  }

  async function loadNewer() {
    try {
      const latest = await api.getDocument(info.id);
      applyInfo(latest);
      showVersion(latest);
    } catch (e) {
      if (e instanceof ApiError && e.status === 404) {
        saver.reset(saver.revision); // the person chose to discard their changes
        setGone(e.message);
      } else setNotice(messageOf(e));
    }
  }

  async function keepMineAsCopy() {
    try {
      const copy = await api.createDocument({
        title: `${info.title.slice(0, 190)} (my copy)`,
        content: editor.getJSON(),
      });
      saver.reset(saver.revision); // the edits are safe in the copy now
      navigate(`/documents/${copy.id}`);
    } catch (e) {
      setNotice(messageOf(e));
    }
  }

  if (gone) return <AccessEnded message={gone} />;
  const stopped = save.state === "conflict" || save.state === "blocked";
  const owned = info.role === "owner";

  return (
    <div className="editor-page">
      <header className="bar">
        <button className="icon-button" aria-label="Back to documents" onClick={() => navigate("/")}>
          <ArrowLeft size={20} />
        </button>
        <div className="title-area">
          <input
            ref={titleInput}
            className="title-input"
            aria-label="Document name"
            value={title}
            maxLength={200}
            readOnly={!canEdit}
            onChange={(event) => setTitle(event.target.value)}
            onBlur={rename}
            onFocus={(event) => info.title === "Untitled document" && event.target.select()}
            onKeyDown={(event) => event.key === "Enter" && event.currentTarget.blur()}
          />
          <span className="muted access">
            {!owned
              ? `Shared by ${info.owner.name}`
              : info.shared_with_count === 0
                ? "Private to you"
                : `Shared with ${info.shared_with_count} ${info.shared_with_count === 1 ? "person" : "people"}`}
          </span>
        </div>
        {canEdit ? (
          <SaveStatus state={save.state} message={save.message} />
        ) : (
          <span className="badge">View only</span>
        )}
        {owned && (
          <button className="button primary" onClick={() => setSharing(true)}>
            <UserPlus size={17} aria-hidden /> Share
          </button>
        )}
      </header>
      {canEdit && (
        <Toolbar editor={editor}>
          <FileButton
            className="tool wide"
            label="Insert file"
            busy={importing}
            onFile={insertFile}
          />
        </Toolbar>
      )}
      {stopped && (
        <div className="banner" role="alert">
          <p>
            {save.message} Your recent changes are still on this page but are not saved.
          </p>
          <button className="button" onClick={keepMineAsCopy}>
            Save mine as a copy
          </button>
          <button className="button" onClick={loadNewer}>
            {save.state === "conflict" ? "Use the newer version" : "Discard my changes"}
          </button>
        </div>
      )}
      {(save.state === "signed-out" || (signedOut && save.state === "saved")) && (
        <div className="banner" role="alert">
          <p>You are signed out. Sign in again in a new tab, then come back to this page.</p>
          <a className="button" href="/" target="_blank" rel="noreferrer">
            Sign in
          </a>
        </div>
      )}
      {notice && (
        <div className="banner quiet" role="status">
          <p>{notice}</p>
          <button className="link-button" onClick={() => setNotice("")}>
            Dismiss
          </button>
        </div>
      )}
      <main className="desk">
        <div
          className={`sheet ${owned ? "own" : "shared"}`}
          onMouseDown={(event) => {
            // Clicking the empty part of the page puts the cursor at the end.
            if (event.target === event.currentTarget && canEdit) {
              event.preventDefault();
              editor.commands.focus("end");
            }
          }}
        >
          <EditorContent editor={editor} />
        </div>
      </main>
      {sharing && (
        <ShareDialog
          document={info}
          onClose={() => setSharing(false)}
          onCountChange={(count) =>
            setInfo((current) => ({ ...current, shared_with_count: count }))
          }
        />
      )}
    </div>
  );
}

const SAVE_LABELS: Record<SaveState, string> = {
  saved: "Saved",
  unsaved: "Saving…", // a save follows within a second; two labels would only flicker
  saving: "Saving…",
  retrying: "Not saved, trying again",
  "signed-out": "Not saved",
  rejected: "Not saved",
  conflict: "Not saved",
  blocked: "Not saved",
};

function SaveStatus({ state, message }: { state: SaveState; message?: string }) {
  const failed = !["saved", "unsaved", "saving"].includes(state);
  return (
    <span className={failed ? "save-status failed" : "save-status"} role="status" title={message}>
      {SAVE_LABELS[state]}
      {state === "rejected" && message ? `. ${message}` : ""}
    </span>
  );
}
