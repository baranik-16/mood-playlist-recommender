"use client";

import {
  AlertTriangle,
  BrainCircuit,
  Check,
  Database,
  Download,
  ExternalLink,
  Link2Off,
  ShieldCheck,
  Trash2,
} from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState, useSyncExternalStore } from "react";

import { AppShell } from "@/components/AppShell";
import { api, logout } from "@/lib/api";
import type {
  CatalogStatus,
  EmotionModelStatus,
  SpotifyStatus,
  User,
} from "@/lib/types";

const languageOptions = [
  ["english", "English"],
  ["tamil", "Tamil"],
  ["telugu", "Telugu"],
  ["hindi", "Hindi"],
] as const;

function subscribeToLocation(callback: () => void) {
  window.addEventListener("popstate", callback);
  return () => window.removeEventListener("popstate", callback);
}

function getLocationSearch() {
  return window.location.search;
}

function getServerLocationSearch() {
  return "";
}

export default function SettingsPage() {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [exploration, setExploration] = useState(35);
  const [languages, setLanguages] = useState<string[]>([]);
  const [spotify, setSpotify] = useState<SpotifyStatus | null>(null);
  const [emotionModel, setEmotionModel] = useState<EmotionModelStatus | null>(null);
  const [catalog, setCatalog] = useState<CatalogStatus | null>(null);
  const [saved, setSaved] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [spotifyBusy, setSpotifyBusy] = useState(false);
  const [privacyBusy, setPrivacyBusy] = useState(false);
  const [privacyMessage, setPrivacyMessage] = useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = useState(false);

  const locationSearch = useSyncExternalStore(
    subscribeToLocation,
    getLocationSearch,
    getServerLocationSearch,
  );

  const spotifyCallbackMessage = useMemo(() => {
    if (!locationSearch) return null;

    const params = new URLSearchParams(locationSearch);
    const state = params.get("spotify");
    const spotifyError = params.get("spotify_error");

    if (state === "connected") {
      return "Spotify connected successfully.";
    }

    if (state === "denied") {
      return "Spotify connection was cancelled.";
    }

    if (state === "error") {
      return spotifyError
        ? `Spotify connection failed: ${spotifyError}`
        : "Spotify could not be connected. Check the backend credentials and redirect URI.";
    }

    return null;
  }, [locationSearch]);

  const displayedMessage = message ?? spotifyCallbackMessage;

  async function refreshSpotifyStatus() {
    try {
      setSpotify(await api.spotifyStatus());
    } catch {
      setSpotify(null);
    }
  }

  useEffect(() => {
    api
      .me()
      .then((u) => {
        setUser(u);
        setExploration(Math.round(u.exploration_default * 100));
        setLanguages(u.preferred_languages ?? []);
      })
      .catch(() => {});

    api
      .spotifyStatus()
      .then(setSpotify)
      .catch(() => setSpotify(null));

    api
      .emotionModelStatus()
      .then(setEmotionModel)
      .catch(() => setEmotionModel(null));

    api
      .catalogStatus()
      .then(setCatalog)
      .catch(() => setCatalog(null));
  }, []);

  function toggleLanguage(language: string) {
    setLanguages((current) =>
      current.includes(language)
        ? current.filter((item) => item !== language)
        : [...current, language],
    );
  }

  async function save() {
    if (!user) return;

    const updated = await api.updatePreferences({
      exploration_default: exploration / 100,
      preferred_languages: languages,
    });

    setUser(updated);
    setLanguages(updated.preferred_languages ?? []);
    setSaved(true);
    window.setTimeout(() => setSaved(false), 1600);
  }

  async function connectSpotify() {
    setSpotifyBusy(true);
    setMessage(null);

    try {
      const response = await api.spotifyConnect();
      window.location.href = response.authorize_url;
    } catch (error) {
      setMessage(
        error instanceof Error
          ? error.message
          : "Could not start Spotify connection",
      );
      setSpotifyBusy(false);
    }
  }

  async function disconnectSpotify() {
    setSpotifyBusy(true);
    setMessage(null);

    try {
      await api.spotifyDisconnect();
      await refreshSpotifyStatus();
      setMessage("Spotify disconnected from this app.");
    } catch (error) {
      setMessage(
        error instanceof Error
          ? error.message
          : "Could not disconnect Spotify",
      );
    } finally {
      setSpotifyBusy(false);
    }
  }

  async function downloadData() {
    setPrivacyBusy(true);
    setPrivacyMessage(null);
    try {
      const payload = await api.exportMyData();
      const blob = new Blob([JSON.stringify(payload, null, 2)], {
        type: "application/json",
      });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = "mood-playlist-personal-data.json";
      link.click();
      URL.revokeObjectURL(url);
      setPrivacyMessage("Personal data export downloaded (excludes passwords and Spotify OAuth tokens).");
    } catch (error) {
      setPrivacyMessage(error instanceof Error ? error.message : "Could not export data");
    } finally {
      setPrivacyBusy(false);
    }
  }

  async function clearHistory() {
    setPrivacyBusy(true);
    setPrivacyMessage(null);
    try {
      const result = await api.clearMyHistory();
      window.sessionStorage.removeItem("last_recommendation");
      setPrivacyMessage(
        `Deleted ${result.deleted_sessions} mood sessions and ${result.deleted_feedback} feedback events. Your taste profile has been reset.`,
      );
    } catch (error) {
      setPrivacyMessage(error instanceof Error ? error.message : "Could not clear history");
    } finally {
      setPrivacyBusy(false);
    }
  }

  async function deleteAccount() {
    setPrivacyBusy(true);
    setPrivacyMessage(null);
    try {
      await api.deleteMyAccount();
      window.sessionStorage.removeItem("last_recommendation");
      logout();
      router.replace("/signup");
    } catch (error) {
      setPrivacyMessage(error instanceof Error ? error.message : "Could not delete account");
      setPrivacyBusy(false);
    }
  }

  return (
    <AppShell>
      <div className="mx-auto max-w-4xl">
        <p className="kicker">Settings</p>
        <h1 className="mt-2 text-4xl font-semibold tracking-[-.05em]">
          Tune the system around you.
        </h1>

        <section className="card mt-7 p-6">
          <h2 className="text-lg font-semibold">Profile</h2>
          <div className="mt-5 grid gap-4 md:grid-cols-2">
            <label className="text-sm font-medium">
              Name
              <input
                className="input mt-2"
                value={user?.display_name ?? ""}
                disabled
              />
            </label>
            <label className="text-sm font-medium">
              Email
              <input
                className="input mt-2"
                value={user?.email ?? ""}
                disabled
              />
            </label>
          </div>
        </section>

        <section className="card mt-5 p-6">
          <h2 className="text-lg font-semibold">Music languages</h2>
          <p className="mt-1 text-sm leading-6 text-[#6e6e67]">
            Saved languages influence every playlist. At least half of a playlist
            will come from your selected languages when no language is explicitly
            requested.
          </p>

          <div className="mt-4 flex flex-wrap gap-2">
            {languageOptions.map(([value, label]) => {
              const selected = languages.includes(value);

              return (
                <button
                  key={value}
                  type="button"
                  onClick={() => toggleLanguage(value)}
                  className={`rounded-full border px-4 py-2.5 text-sm font-medium transition ${
                    selected
                      ? "border-[#171713] bg-[#171713] text-white"
                      : "border-[#deddd6] bg-white hover:border-[#b8b5aa]"
                  }`}
                >
                  {label}
                  {selected ? " ✓" : ""}
                </button>
              );
            })}
          </div>

          <p className="mt-3 text-xs leading-5 text-[#77776f]">
            A language written directly in your mood request takes priority. For
            example, “I want sad Tamil songs” produces a Tamil-only playlist for
            that session.
          </p>

          <button
            onClick={save}
            className="secondary mt-4 flex items-center gap-2"
          >
            {saved && <Check size={15} />} Save language preferences
          </button>
        </section>

        <section className="card mt-5 p-6">
          <h2 className="text-lg font-semibold">Default discovery level</h2>
          <p className="mt-1 text-sm text-[#6e6e67]">
            This becomes the starting point for the Familiar ↔ Discover control.
          </p>

          <div className="mt-5 flex items-center gap-5">
            <span className="text-sm">Familiar</span>
            <input
              className="w-full accent-[#6c5ce7]"
              type="range"
              min="0"
              max="100"
              value={exploration}
              onChange={(e) => setExploration(Number(e.target.value))}
            />
            <span className="text-sm">Discover</span>
            <b className="w-12 text-right">{exploration}%</b>
          </div>

          <button
            onClick={save}
            className="secondary mt-5 flex items-center gap-2"
          >
            {saved && <Check size={15} />} Save preferences
          </button>
        </section>

        <section className="card mt-5 p-6">
          <div className="flex flex-col justify-between gap-5 md:flex-row md:items-start">
            <div className="max-w-2xl">
              <h2 className="text-lg font-semibold">Spotify</h2>
              <p className="mt-1 text-sm leading-6 text-[#6e6e67]">
                Connect Spotify to resolve each recommended song to its exact
                Spotify track and export the complete generated playlist.
              </p>

              <div className="mt-4 flex items-start gap-2 rounded-xl bg-[#f4f8f5] p-3 text-xs leading-5 text-[#4e6656]">
                <ShieldCheck size={15} className="mt-0.5 shrink-0" />
                <span>
                  We never ask for or store your Spotify password. Spotify handles
                  sign-in and consent directly through OAuth; this app only stores
                  encrypted OAuth tokens after you approve access.
                </span>
              </div>
            </div>

            {spotify?.connected ? (
              <button
                onClick={disconnectSpotify}
                disabled={spotifyBusy}
                className="secondary flex shrink-0 items-center gap-2"
              >
                <Link2Off size={15} />
                {spotifyBusy ? "Disconnecting…" : "Disconnect Spotify"}
              </button>
            ) : (
              <button
                onClick={connectSpotify}
                disabled={!spotify?.configured || spotifyBusy}
                className="primary flex shrink-0 items-center gap-2"
              >
                {spotifyBusy
                  ? "Opening Spotify…"
                  : spotify?.configured
                    ? "Connect Spotify"
                    : "Add Spotify app credentials"}
                <ExternalLink size={15} />
              </button>
            )}
          </div>

          {spotify?.connected && (
            <div className="mt-4 rounded-xl border border-[#cde5d5] bg-[#eef9f2] p-3 text-sm text-[#3f714e]">
              Connected
              {spotify.display_name ? ` as ${spotify.display_name}` : ""}. Track
              links and playlist export are enabled.
            </div>
          )}

          {spotify && !spotify.configured && (
            <div className="mt-4 rounded-xl bg-[#fff3df] p-3 text-xs leading-5 text-[#79592a]">
              Add your Spotify Developer App <b>Client ID</b> and{" "}
              <b>Client Secret</b> to <code>backend/.env</code>, and register the
              redirect URI{" "}
              <code>http://127.0.0.1:8000/api/v1/spotify/callback</code> in the
              Spotify Developer Dashboard. These are app credentials, not your
              Spotify username/password.
            </div>
          )}

          {displayedMessage && (
            <p className="mt-4 rounded-xl bg-[#f4f3ee] p-3 text-sm text-[#5f5f58]">
              {displayedMessage}
            </p>
          )}
        </section>

        <section className="card mt-5 p-6">
          <div className="flex items-start gap-3">
            <div className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-[#efedff] text-[#6456d8]">
              <BrainCircuit size={18} />
            </div>

            <div className="min-w-0">
              <h2 className="text-lg font-semibold">Emotion model</h2>
              <p className="mt-1 text-sm leading-6 text-[#6e6e67]">
                The real GoEmotions transformer remains the active emotion inference layer in v0.5.
                The deterministic rules engine is retained only as a transparent
                development fallback.
              </p>
            </div>
          </div>

          {emotionModel ? (
            <div className="mt-4 grid gap-3 md:grid-cols-2">
              <div className="rounded-2xl border border-[#e2e0d9] bg-[#faf9f5] p-4">
                <p className="text-xs uppercase tracking-[.12em] text-[#85857d]">
                  Active backend
                </p>
                <p className="mt-1 font-semibold">{emotionModel.active_backend}</p>
                <p className="mt-1 break-all text-xs text-[#6e6e67]">
                  {emotionModel.active_version}
                </p>
              </div>

              <div className="rounded-2xl border border-[#e2e0d9] bg-[#faf9f5] p-4">
                <p className="text-xs uppercase tracking-[.12em] text-[#85857d]">
                  Runtime state
                </p>
                <p className="mt-1 font-semibold">
                  {emotionModel.loaded ? "Model loaded" : "Lazy-load pending"}
                </p>
                <p className="mt-1 text-xs text-[#6e6e67]">
                  Configured mode: {emotionModel.configured_backend}
                </p>
              </div>
            </div>
          ) : (
            <p className="mt-4 text-sm text-[#6e6e67]">
              Model status is unavailable.
            </p>
          )}

          {emotionModel?.using_fallback && (
            <div className="mt-4 flex items-start gap-2 rounded-xl bg-[#fff3df] p-3 text-xs leading-5 text-[#79592a]">
              <AlertTriangle size={15} className="mt-0.5 shrink-0" />
              <span>
                Transformer inference is not active. Install{" "}
                <code>backend/requirements-ml.txt</code>, restart FastAPI, and
                generate a new playlist. The backend will then load the configured
                transformer automatically.
              </span>
            </div>
          )}
        </section>

        <section className="card mt-5 p-6">
          <div className="flex items-start gap-3">
            <div className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-[#eaf3ff] text-[#315f9b]">
              <Database size={18} />
            </div>

            <div className="min-w-0">
              <h2 className="text-lg font-semibold">
                Recommendation catalogue
              </h2>
              <p className="mt-1 text-sm leading-6 text-[#6e6e67]">
                v0.5 ranks songs from a database-backed catalogue instead of a
                hard-coded list. The bundled seed works immediately; the optional
                catalogue setup imports the much larger public dataset used in the
                original notebook.
              </p>
            </div>
          </div>

          {catalog ? (
            <>
              <div className="mt-4 grid gap-3 md:grid-cols-3">
                <div className="rounded-2xl border border-[#e2e0d9] bg-[#faf9f5] p-4">
                  <p className="text-xs uppercase tracking-[.12em] text-[#85857d]">
                    Tracks available
                  </p>
                  <p className="mt-1 text-2xl font-semibold">
                    {catalog.total_tracks.toLocaleString()}
                  </p>
                </div>

                <div className="rounded-2xl border border-[#e2e0d9] bg-[#faf9f5] p-4">
                  <p className="text-xs uppercase tracking-[.12em] text-[#85857d]">
                    Catalogue mode
                  </p>
                  <p className="mt-1 font-semibold">
                    {catalog.using_full_catalog ? "Full dataset" : "Bundled seed"}
                  </p>
                  <p className="mt-1 text-xs text-[#6e6e67]">
                    {catalog.using_full_catalog
                      ? "Dataset audio features + regional overlay"
                      : "Curated development features"}
                  </p>
                </div>

                <div className="rounded-2xl border border-[#e2e0d9] bg-[#faf9f5] p-4">
                  <p className="text-xs uppercase tracking-[.12em] text-[#85857d]">
                    Regional coverage
                  </p>
                  <p className="mt-1 text-sm font-semibold">
                    Tamil {catalog.languages.tamil ?? 0} · Telugu{" "}
                    {catalog.languages.telugu ?? 0} · Hindi{" "}
                    {catalog.languages.hindi ?? 0}
                  </p>
                  <p className="mt-1 text-xs text-[#6e6e67]">
                    Explicit language requests remain hard constraints.
                  </p>
                </div>
              </div>

              {!catalog.using_full_catalog && (
                <div className="mt-4 rounded-xl bg-[#fff3df] p-3 text-xs leading-5 text-[#79592a]">
                  For the large catalogue, run{" "}
                  <code>.\scripts\setup-catalog.ps1</code> from the project root,
                  then restart FastAPI.
                </div>
              )}
            </>
          ) : (
            <p className="mt-4 text-sm text-[#6e6e67]">
              Catalogue status is unavailable.
            </p>
          )}
        </section>

        <section className="card mt-5 p-6">
          <h2 className="text-lg font-semibold">Privacy &amp; your data</h2>
          <p className="mt-2 text-sm leading-6 text-[#6e6e67]">
            Mood descriptions can be personal. Application logs never record raw mood text,
            passwords, or Spotify OAuth tokens. You can export your data, clear your listening
            history and learned taste profile, or permanently delete your account below.
          </p>

          <div className="mt-5 flex flex-wrap gap-3">
            <button
              type="button"
              onClick={downloadData}
              disabled={privacyBusy}
              className="secondary flex items-center gap-2 text-sm"
            >
              <Download size={15} /> Export my data (JSON)
            </button>

            <button
              type="button"
              onClick={clearHistory}
              disabled={privacyBusy}
              className="secondary flex items-center gap-2 text-sm"
            >
              <Trash2 size={15} /> Clear mood &amp; feedback history
            </button>

            {!confirmDelete ? (
              <button
                type="button"
                onClick={() => setConfirmDelete(true)}
                disabled={privacyBusy}
                className="rounded-full border border-[#e7c4bc] bg-[#fff5f2] px-4 py-2.5 text-sm font-semibold text-[#9a402c] transition hover:bg-[#ffe9e3]"
              >
                Delete account
              </button>
            ) : (
              <div className="flex flex-wrap items-center gap-2 rounded-2xl border border-[#e7c4bc] bg-[#fff5f2] px-3 py-2 text-xs text-[#9a402c]">
                <span>Permanently delete your account and all history?</span>
                <button
                  type="button"
                  onClick={deleteAccount}
                  disabled={privacyBusy}
                  className="rounded-full bg-[#9a402c] px-3 py-1.5 font-semibold text-white"
                >
                  Confirm delete
                </button>
                <button
                  type="button"
                  onClick={() => setConfirmDelete(false)}
                  className="rounded-full border border-[#d8c7c2] bg-white px-3 py-1.5 font-semibold text-[#5f5f58]"
                >
                  Cancel
                </button>
              </div>
            )}
          </div>

          {privacyMessage && (
            <p className="mt-4 rounded-xl bg-[#f4f3ee] p-3 text-sm text-[#5f5f58]">
              {privacyMessage}
            </p>
          )}
        </section>
      </div>
    </AppShell>
  );
}
