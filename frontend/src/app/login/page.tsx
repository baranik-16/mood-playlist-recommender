"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";

import { Brand } from "@/components/Brand";
import { api, persistAuth } from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setLoading(true); setError("");
    try {
      const result = await api.login({ email, password });
      persistAuth(result.access_token, result.user);
      router.push("/dashboard");
    } catch (err) { setError(err instanceof Error ? err.message : "Unable to sign in"); }
    finally { setLoading(false); }
  }

  return (
    <main className="mx-auto min-h-screen max-w-6xl px-5 py-7">
      <Brand />
      <div className="mx-auto mt-20 max-w-md card p-7 md:p-9">
        <p className="kicker">Welcome back</p>
        <h1 className="mt-3 text-3xl font-semibold tracking-[-.04em]">Sign in to your mood space.</h1>
        <form onSubmit={submit} className="mt-7 space-y-4">
          <label className="block text-sm font-medium">Email<input className="input mt-2" type="email" value={email} onChange={e => setEmail(e.target.value)} required /></label>
          <label className="block text-sm font-medium">Password<input className="input mt-2" type="password" value={password} onChange={e => setPassword(e.target.value)} required /></label>
          {error && <p className="rounded-xl bg-[#fff0ec] p-3 text-sm text-[#9f402c]">{error}</p>}
          <button className="primary w-full" disabled={loading}>{loading ? "Signing in…" : "Sign in"}</button>
        </form>
        <p className="mt-5 text-center text-sm text-[#74746d]">New here? <Link className="font-semibold text-[#5546cf]" href="/signup">Create an account</Link></p>
      </div>
    </main>
  );
}
