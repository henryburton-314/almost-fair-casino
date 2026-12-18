import { FormEvent, useState } from "react";
import { ApiError, api } from "../api";
import { useSession } from "../session";

export function AuthPanel() {
  const { setSession } = useSession();
  const [mode, setMode] = useState<"login" | "register">("register");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const result =
        mode === "register" ? await api.register(username, password) : await api.login(username, password);
      setSession({ token: result.token, user: result.user }, result.balance);
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "The table could not be reached.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="auth-panel" onSubmit={submit}>
      <div className="segmented" role="tablist" aria-label="Account">
        <button type="button" aria-selected={mode === "register"} onClick={() => setMode("register")}>
          Register
        </button>
        <button type="button" aria-selected={mode === "login"} onClick={() => setMode("login")}>
          Sign in
        </button>
      </div>
      <p className="fine">
        New accounts receive demo credits. They cannot be withdrawn, transferred, or exchanged for anything of value.
      </p>
      <label>
        Username
        <input
          value={username}
          onChange={(event) => setUsername(event.target.value)}
          autoComplete="username"
          minLength={3}
          maxLength={20}
          required
        />
      </label>
      <label>
        Password
        <input
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          type="password"
          autoComplete={mode === "register" ? "new-password" : "current-password"}
          minLength={8}
          maxLength={72}
          required
        />
      </label>
      {error && (
        <p className="form-error" role="alert">
          {error}
        </p>
      )}
      <button className="primary" type="submit" disabled={busy}>
        {busy ? "Please wait" : mode === "register" ? "Create demo account" : "Sign in"}
      </button>
    </form>
  );
}
