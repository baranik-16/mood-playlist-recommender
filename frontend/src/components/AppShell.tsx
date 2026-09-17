"use client";

import { BarChart3, Fingerprint, Headphones, Home, LogOut, Settings, Sparkles } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";

import { Brand } from "@/components/Brand";
import { logout } from "@/lib/api";

const nav = [
  ["/dashboard", "Overview", Home],
  ["/mood", "Create playlist", Sparkles],
  ["/recommendations", "Recommendations", Headphones],
  ["/history", "Mood journey", BarChart3],
  ["/taste", "Taste profile", Fingerprint],
  ["/settings", "Settings", Settings],
] as const;

export function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();

  useEffect(() => {
    if (!window.localStorage.getItem("mood_token")) {
      router.replace("/login");
    }
  }, [router]);

  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[250px_1fr]">
      <aside className="border-b border-[#deddd6] bg-white/70 p-5 backdrop-blur lg:min-h-screen lg:border-b-0 lg:border-r lg:p-7">
        <Brand />
        <nav className="mt-8 flex gap-2 overflow-x-auto lg:flex-col">
          {nav.map(([href, label, Icon]) => {
            const active = pathname === href;
            return (
              <Link
                key={href}
                href={href}
                className={`flex shrink-0 items-center gap-3 rounded-2xl px-3.5 py-3 text-sm font-medium transition ${
                  active ? "bg-[#171713] text-white" : "text-[#5f5f58] hover:bg-[#f2f1ec] hover:text-[#171713]"
                }`}
              >
                <Icon size={17} /> {label}
              </Link>
            );
          })}
        </nav>
        <button
          onClick={() => {
            logout();
            router.replace("/login");
          }}
          className="mt-8 flex items-center gap-3 px-3 text-sm text-[#77776f] lg:mt-[45vh]"
        >
          <LogOut size={17} /> Sign out
        </button>
      </aside>
      <main className="min-w-0 p-5 md:p-8 lg:p-10">{children}</main>
    </div>
  );
}
