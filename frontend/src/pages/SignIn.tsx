import { useEffect, useState, type FormEvent } from "react";
import { api, messageOf, type DemoAccount, type User } from "../api";

export function SignIn({ onSignIn }: { onSignIn: (user: User) => void }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [demo, setDemo] = useState<DemoAccount[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    document.title = "Sign in to Foolscap";
    api.demoAccounts().then(setDemo, () => undefined);
  }, []);

  async function signIn(credentials: { email: string; password: string }) {
    setBusy(true);
    setError("");
    try {
      onSignIn(await api.login(credentials.email, credentials.password));
    } catch (e) {
      setError(messageOf(e));
      setBusy(false);
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    void signIn({ email, password });
  }

  return (
    <main className="sign-in">
      <div className="sheet own">
        <h1>Foolscap</h1>
        <p>Write documents, bring in files, and share them with your team.</p>
        <form onSubmit={submit}>
          <label>
            Email address
            <input
              type="email"
              autoComplete="username"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </label>
          <label>
            Password
            <input
              type="password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </label>
          {error && (
            <p className="error" role="alert">
              {error}
            </p>
          )}
          <button className="button primary" disabled={busy}>
            Sign in
          </button>
        </form>
        {demo.length > 0 && (
          <section className="demo">
            <h2>Try it with a demo account</h2>
            <p className="muted">
              To see sharing from both sides, use a second account in a private window.
            </p>
            <div className="demo-buttons">
              {demo.map((account) => (
                <button
                  key={account.email}
                  className="button"
                  disabled={busy}
                  onClick={() => signIn(account)}
                >
                  {account.name}
                </button>
              ))}
            </div>
          </section>
        )}
      </div>
    </main>
  );
}
