export type FaceRecord = {
  face_id: string;
  photo_id: string;
  bbox: { x: number; y: number; w: number; h: number };
  det_score: number;
  quality: number;
};
export type UploadResponse = { photo_id: string; url: string; faces: FaceRecord[]; message: string };
export type Health = { status: string; public_search_enabled: boolean; indexed_faces: number | null };
export type Me = { name: string };
export type LibraryItem = { photo_id: string; url: string; indexed_at: number; face_count: number };
export type PublicSearch = { matches: { photo_id: string; url: string; score: number }[] };

// ---- auth -------------------------------------------------------------------
// The session token lives in sessionStorage (cleared when the tab closes) and is
// sent as a bearer token. The backend enforces access; the UI only hides controls.

const KEY = "fsa.accessKey";
export const AUTH_EVENT = "fsa-auth";

export function getAccessKey(): string | null {
  if (typeof window === "undefined") return null;
  try {
    return window.sessionStorage.getItem(KEY);
  } catch {
    return null;
  }
}

export function setAccessKey(k: string | null) {
  try {
    if (k) window.sessionStorage.setItem(KEY, k);
    else window.sessionStorage.removeItem(KEY);
  } catch {
    /* storage unavailable */
  }
  window.dispatchEvent(new Event(AUTH_EVENT));
}

async function call(path: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers);
  const k = getAccessKey();
  if (k) headers.set("Authorization", `Bearer ${k}`);
  const r = await fetch(`/api${path}`, { cache: "no-store", ...init, headers });
  if (!r.ok) {
    let msg = r.statusText;
    try {
      const body = await r.json();
      msg = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail ?? body);
    } catch {
      /* not json */
    }
    if (r.status === 401) msg = "Sign in required. " + msg;
    throw new Error(msg);
  }
  return r;
}

const json = <T>(path: string, init?: RequestInit) => call(path, init).then((r) => r.json() as Promise<T>);
const withFile = (file: File): RequestInit => {
  const fd = new FormData();
  fd.append("file", file);
  return { method: "POST", body: fd };
};

export const whoami = () => json<Me>("/auth/me");
export const getHealth = () => json<Health>("/health");

/** Admin sign-in with username + password. Returns a short session token. */
export async function login(username: string, password: string): Promise<string> {
  const r = await fetch("/api/auth/login", {
    method: "POST",
    cache: "no-store",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
  if (r.status === 429) throw new Error("Too many attempts. Please wait a few minutes and try again.");
  if (!r.ok) throw new Error("Wrong username or password.");
  return (await r.json()).token as string;
}

export async function logout() {
  try {
    await call("/auth/logout", { method: "POST" });
  } catch {
    /* the session may already be gone */
  }
  setAccessKey(null);
}

// ---- search (no account) ----------------------------------------------------

export const publicSearch = (file: File) => json<PublicSearch>("/public/search", withFile(file));
// Bundled demo photos (backend app/demo_samples): searched by name, nothing is uploaded.
export const getDemoSamples = () => json<{ samples: string[] }>("/public/demo");
export const demoSearch = (id: string) => json<PublicSearch>(`/public/demo/${id}/search`, { method: "POST" });

// ---- library ----------------------------------------------------------------

/** Everyone can look at the library. */
export const getLibrary = () => json<{ count: number; items: LibraryItem[] }>("/public/library");

// Changing it needs the admin.
export const uploadPhoto = (file: File) => json<UploadResponse>("/upload", withFile(file));
export const deletePhoto = (photo_id: string) => json(`/photos/${photo_id}`, { method: "DELETE" });

export async function photoObjectUrl(photo_id: string): Promise<string> {
  const r = await call(`/photos/${photo_id}`);
  return URL.createObjectURL(await r.blob());
}
