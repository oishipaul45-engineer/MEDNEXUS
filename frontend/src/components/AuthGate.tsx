import { useEffect, useState } from "react";
import type { FormEvent, ReactNode } from "react";
import type { Session } from "@supabase/supabase-js";
import { supabase } from "../services/supabase";
import "./auth.css";

export default function AuthGate({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null>(null);
  const [ready, setReady] = useState(false);
  const [mode, setMode] = useState<"signin" | "signup" | "reset" | "update">(
    "signin",
  );
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    supabase.auth
      .getSession()
      .then(({ data, error }) => {
        setSession(data.session);
        if (error) setError(error.message);
        setReady(true);
      })
      .catch(() => {
        setError("Authentication service unavailable.");
        setReady(true);
      });

    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange((event, next) => {
      setSession(next);
      if (event === "PASSWORD_RECOVERY") setMode("update");
      setReady(true);
    });

    return () => subscription.unsubscribe();
  }, []);

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (busy) return;

    setBusy(true);
    setError("");
    setMessage("");

    try {
      if (mode === "signup") {
        const { data, error } = await supabase.auth.signUp({
          email,
          password,
          options: {
            data: { full_name: name },
            emailRedirectTo: window.location.origin,
          },
        });

        if (error) throw error;

        if (!data.session) {
          setMessage("Check your email to confirm your account.");
          setMode("signin");
        }
      } else if (mode === "reset") {
        const { error } = await supabase.auth.resetPasswordForEmail(email, {
          redirectTo: window.location.origin,
        });
        if (error) throw error;
        setMessage("If the account exists, a recovery link will be sent.");
      } else if (mode === "update") {
        const { error } = await supabase.auth.updateUser({ password });
        if (error) throw error;
        setMode("signin");
        setMessage("Password updated.");
      } else {
        const { error } = await supabase.auth.signInWithPassword({
          email,
          password,
        });
        if (error) throw error;
      }

      setPassword("");
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  async function logout() {
    setError("");
    const { error } = await supabase.auth.signOut();
    if (error) setError(error.message);
    else {
      setSession(null);
      setMode("signin");
      setPassword("");
    }
  }

  if (!ready)
    return (
      <div className="mn-auth-loading" role="status" aria-live="polite">
        MEDNEXUS / ESTABLISHING SESSION...
      </div>
    );

  if (session && mode !== "update")
    return (
      <>
        <div className="mn-account">
          <span className="mn-account-avatar">
            {String(
              session.user.user_metadata.full_name || session.user.email || "M",
            )
              .charAt(0)
              .toUpperCase()}
          </span>
          <div className="mn-account-copy">
            <strong>
              {session.user.user_metadata.full_name || "Researcher"}
            </strong>
            <small>{session.user.email}</small>
          </div>
          <button onClick={logout}>Sign out</button>
          {error && <span role="alert">{error}</span>}
        </div>
        {children}
      </>
    );

  return (
    <main className="mn-auth">
      <section className="mn-auth-story">
        <img src="/mednexus-header.webp" alt="MEDNEXUS" />
        <span className="mn-auth-kicker">
          INDEPENDENT RESEARCH SYSTEM / ACCESS
        </span>
        <h1>
          Medicine.
          <br />
          <em>Before</em>
          <br />
          the crisis.
        </h1>
        <p>
          Enter a predictive intelligence workspace built around the invisible
          infrastructure of healthcare.
        </p>
        <img
          className="mn-auth-photo"
          src="/india-care/twin.webp"
          alt="Healthcare research and patient care"
        />
        <small>SIMULATED RESEARCH / HUMAN APPROVAL REQUIRED</small>
      </section>

      <section className="mn-auth-form-area">
        <form className="mn-auth-form" onSubmit={submit} aria-busy={busy}>
          <span className="mn-auth-kicker">MEDNEXUS / SECURE ACCESS</span>

          <h2>
            {mode === "signup"
              ? "Begin with care."
              : mode === "reset"
                ? "Recover access."
                : mode === "update"
                  ? "New password."
                  : "Welcome back."}
          </h2>

          <p>Your intelligence workspace awaits.</p>

          {mode === "signup" && (
            <label>
              Full name
              <input
                required
                autoComplete="name"
                maxLength={100}
                value={name}
                onChange={(e) => setName(e.target.value)}
              />
            </label>
          )}

          {mode !== "update" && (
            <label>
              Email address
              <input
                required
                type="email"
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
            </label>
          )}

          {mode !== "reset" && (
            <label>
              Password
              <input
                required
                type="password"
                minLength={8}
                autoComplete={
                  mode === "signin" ? "current-password" : "new-password"
                }
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </label>
          )}

          {error && (
            <div className="mn-auth-error" role="alert">
              {error}
            </div>
          )}

          {message && (
            <div className="mn-auth-message" role="status">
              {message}
            </div>
          )}

          <button className="mn-auth-submit" disabled={busy}>
            {busy
              ? "Please wait..."
              : mode === "signup"
                ? "Create account"
                : mode === "reset"
                  ? "Send recovery link"
                  : mode === "update"
                    ? "Update password"
                    : "Sign in"}
            {" \u2197"}
          </button>

          {mode === "signin" && (
            <button
              type="button"
              className="mn-auth-link"
              onClick={() => {
                setMode("reset");
                setError("");
                setMessage("");
              }}
            >
              Forgot password?
            </button>
          )}

          {mode !== "update" && (
            <button
              type="button"
              className="mn-auth-link"
              onClick={() => {
                setMode(mode === "signin" ? "signup" : "signin");
                setError("");
                setMessage("");
                setPassword("");
              }}
            >
              {mode === "signin"
                ? "New to MEDNEXUS? Create account"
                : "Already registered? Sign in"}
            </button>
          )}
        </form>
      </section>
    </main>
  );
}
