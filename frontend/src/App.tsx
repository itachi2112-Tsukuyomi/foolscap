import { useEffect, useState } from "react";
import { Navigate, Route, Routes, useParams } from "react-router-dom";
import { ApiError, api, messageOf, type User } from "./api";
import { DocumentList } from "./pages/DocumentList";
import { EditorPage } from "./pages/EditorPage";
import { SignIn } from "./pages/SignIn";

export function App() {
  const [user, setUser] = useState<User | null>(null);
  const [status, setStatus] = useState<"loading" | "ready" | string>("loading");

  useEffect(() => {
    api
      .me()
      .then(setUser)
      .then(() => setStatus("ready"))
      .catch((error) =>
        setStatus(error instanceof ApiError && error.status === 401 ? "ready" : messageOf(error)),
      );
  }, []);

  if (status === "loading") return <p className="page-message">Loading…</p>;
  if (status !== "ready") {
    return (
      <div className="page-message">
        <p>{status}</p>
        <button className="button" onClick={() => location.reload()}>
          Reload
        </button>
      </div>
    );
  }
  // The address stays as it is, so a document link still works after signing in.
  if (!user) return <SignIn onSignIn={setUser} />;

  async function signOut() {
    await api.logout().catch(() => undefined);
    setUser(null);
  }

  return (
    <Routes>
      <Route path="/" element={<DocumentList user={user} onSignOut={signOut} />} />
      <Route path="/documents/:id" element={<EditorRoute />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

function EditorRoute() {
  const { id = "" } = useParams();
  return <EditorPage key={id} id={id} />; // the key gives each document a fresh editor
}
