import { useEffect, useState, type FormEvent } from "react";
import {
  api,
  messageOf,
  type DemoAccount,
  type DocumentSummary,
  type Share,
  type ShareRole,
} from "../api";
import { Modal } from "./Modal";

export function ShareDialog(props: {
  document: DocumentSummary;
  onClose: () => void;
  onCountChange: (count: number) => void;
}) {
  const { document, onCountChange } = props;
  const [shares, setShares] = useState<Share[] | null>(null);
  const [demo, setDemo] = useState<DemoAccount[]>([]);
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<ShareRole>("editor");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.listShares(document.id).then(setShares, (e) => setError(messageOf(e)));
    api.demoAccounts().then(setDemo, () => undefined);
  }, [document.id]);

  /** Runs one change, then shows what the server now has. */
  async function apply(change: () => Promise<unknown>): Promise<boolean> {
    setBusy(true);
    setError("");
    try {
      await change();
      const latest = await api.listShares(document.id);
      setShares(latest);
      onCountChange(latest.length);
      return true;
    } catch (e) {
      setError(messageOf(e));
      return false;
    } finally {
      setBusy(false);
    }
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (await apply(() => api.share(document.id, email, role))) setEmail("");
  }

  const suggestions = demo.filter(
    (account) =>
      account.email !== document.owner.email &&
      !shares?.some((share) => share.user.email === account.email),
  );

  return (
    <Modal title={`Share “${document.title}”`} onClose={props.onClose}>
      <form className="share-form" onSubmit={submit}>
        <label className="grow">
          Email address
          <input
            type="email"
            required
            autoFocus
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
        </label>
        <label>
          Access
          <RoleSelect label="Access" value={role} onChange={setRole} />
        </label>
        <button className="button primary" disabled={busy}>
          Share
        </button>
      </form>
      {suggestions.length > 0 && (
        <p className="hint">
          Demo accounts:{" "}
          {suggestions.map((account) => (
            <button
              key={account.email}
              type="button"
              className="link-button"
              onClick={() => setEmail(account.email)}
            >
              {account.email}
            </button>
          ))}
        </p>
      )}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}

      <h3>People with access</h3>
      <ul className="people">
        <Person name={`${document.owner.name} (you)`} email={document.owner.email}>
          <span className="muted">Owner</span>
        </Person>
        {shares?.map((share) => (
          <Person key={share.user.id} name={share.user.name} email={share.user.email}>
            <RoleSelect
              label={`Access for ${share.user.name}`}
              value={share.role}
              disabled={busy}
              onChange={(next) => apply(() => api.share(document.id, share.user.email, next))}
            />
            <button
              className="link-button danger"
              disabled={busy}
              aria-label={`Remove ${share.user.name}`}
              onClick={() => apply(() => api.removeShare(document.id, share.user.id))}
            >
              Remove
            </button>
          </Person>
        ))}
      </ul>
    </Modal>
  );
}

function Person(props: { name: string; email: string; children: React.ReactNode }) {
  return (
    <li>
      <span className="grow">
        <strong>{props.name}</strong>
        <span className="muted">{props.email}</span>
      </span>
      {props.children}
    </li>
  );
}

function RoleSelect(props: {
  value: ShareRole;
  onChange: (role: ShareRole) => void;
  label?: string;
  disabled?: boolean;
}) {
  return (
    <select
      aria-label={props.label}
      value={props.value}
      disabled={props.disabled}
      onChange={(event) => props.onChange(event.target.value as ShareRole)}
    >
      <option value="editor">Can edit</option>
      <option value="viewer">Can view</option>
    </select>
  );
}
