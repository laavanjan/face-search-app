"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Alert, Icon, Spinner } from "@/components/ui";
import { login, setAccessKey } from "@/lib/api";

export default function SignInPage() {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const router = useRouter();

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setErr(null);
    setBusy(true);
    try {
      setAccessKey(await login(username.trim(), password));
      router.push("/upload");
    } catch (e: any) {
      setErr(e.message ?? "Could not sign in.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex justify-center py-6 sm:py-10">
      <section className="card w-full max-w-md p-6 sm:p-8">
        <div className="mb-5 flex h-11 w-11 items-center justify-center rounded-xl bg-accent/10 text-accent">
          <Icon name="lock" className="h-5 w-5" />
        </div>
        <h1 className="text-2xl font-semibold tracking-tight text-fg">Admin sign in</h1>
        <p className="mb-6 mt-2 text-sm leading-relaxed text-muted">
          Only the site admin needs to sign in, to add or remove photos. Visitors can{" "}
          <Link href="/" className="link">find themselves</Link> without an account.
        </p>
        <form onSubmit={submit} className="space-y-4">
          <div>
            <label htmlFor="username" className="label">Username</label>
            <input
              id="username"
              autoComplete="username"
              className="input"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
            />
          </div>
          <div>
            <label htmlFor="password" className="label">Password</label>
            <input
              id="password"
              type="password"
              autoComplete="current-password"
              className={`input ${err ? "input-error" : ""}`}
              aria-invalid={!!err}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </div>
          {err && <Alert tone="danger">{err}</Alert>}
          <button className="btn w-full" disabled={!username.trim() || !password || busy}>
            {busy && <Spinner />}
            Sign in
          </button>
        </form>
      </section>
    </div>
  );
}
