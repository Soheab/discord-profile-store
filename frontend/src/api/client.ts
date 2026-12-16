import type * as S from "./schema.ts";

/** Mount prefix when hosted under a subpath (e.g. "/discordprofiles"), or "" at root. */
export const BASE_PATH = (import.meta.env["VITE_BASE_PATH"] ?? "").replace(/\/+$/, "");

/** Prefix root-relative paths with ``BASE_PATH``, leaving external/data/blob URLs untouched. */
export function appPath(path: string): string {
  if (BASE_PATH === "" || !path.startsWith("/") || path.startsWith("//") || path.startsWith(`${BASE_PATH}/`)) {
    return path;
  }
  return `${BASE_PATH}${path}`;
}

/** An error response from the API, with the server's message when it sent one. */
export class ApiError extends Error {
  readonly status: number;
  readonly retryAfter: number | null;

  constructor(status: number, message: string, retryAfter: number | null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.retryAfter = retryAfter;
  }
}

type Method = "GET" | "POST" | "PUT" | "PATCH" | "DELETE";

async function readError(response: Response): Promise<string> {
  try {
    const body: unknown = await response.json();
    if (body !== null && typeof body === "object" && "detail" in body && typeof body.detail === "string") {
      return body.detail;
    }
  } catch {
    // Not JSON; fall through to the status text.
  }
  return response.statusText || `Request failed (${response.status})`;
}

async function request<T>(method: Method, path: string, body?: unknown): Promise<T> {
  const init: RequestInit = { method, credentials: "same-origin", headers: { Accept: "application/json" } };
  if (body !== undefined) {
    init.headers = { ...init.headers, "Content-Type": "application/json" };
    init.body = JSON.stringify(body);
  }
  const response = await fetch(appPath(path), init);
  if (!response.ok) {
    const retry = response.headers.get("Retry-After");
    throw new ApiError(response.status, await readError(response), retry === null ? null : Number(retry));
  }
  if (response.status === 204 || response.headers.get("Content-Length") === "0") {
    return undefined as T;
  }
  const type = response.headers.get("Content-Type") ?? "";
  return (type.includes("json") ? await response.json() : await response.text()) as T;
}

const get = <T>(path: string) => request<T>("GET", path);
const id = (value: string | number) => encodeURIComponent(String(value));

/** Read a picked file as the base64 string the API takes for images. */
export function fileToBase64(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.addEventListener("load", () => {
      const url = String(reader.result);
      resolve(url.slice(url.indexOf(",") + 1));
    });
    reader.addEventListener("error", () => reject(reader.error ?? new Error("Couldn't read the file.")));
    reader.readAsDataURL(file);
  });
}

export const api = {
  session: () => get<S.SessionState>("/api/session"),
  catalog: () => get<S.Catalog>("/api/catalog"),
  logout: () => request<void>("POST", "/auth/logout"),
  logoutAll: () => request<void>("POST", "/auth/logout-all"),

  legal: () => get<S.LegalInfo>("/api/legal"),
  acceptLegal: () => request<void>("POST", "/api/legal/accept", { accept: true } satisfies S.AcceptInput),

  current: () => get<S.CurrentView>("/api/current"),
  currentOptions: () => get<S.ProfileOptions>("/api/current/options"),
  currentTags: (refresh = false) => get<S.TaggedGuild[]>(`/api/current/tags${refresh ? "?refresh=true" : ""}`),
  currentBadges: () => get<S.BadgeState>("/api/current/badges"),
  refreshCurrent: () => request<void>("POST", "/api/current/refresh"),
  editCurrent: (edit: S.LiveEdit) => request<S.EditResult>("PATCH", "/api/current", edit),

  profiles: () => get<S.SnapshotView[]>("/api/profiles"),
  profile: (profileId: number) => get<S.SnapshotView>(`/api/profiles/${id(profileId)}`),
  saveCurrent: (name: string) => request<S.SnapshotView>("POST", "/api/profiles", { name } satisfies S.NameInput),
  editProfile: (profileId: number, edit: S.SnapshotEdit) =>
    request<S.SnapshotView>("PATCH", `/api/profiles/${id(profileId)}`, edit),
  deleteProfile: (profileId: number) => request<void>("DELETE", `/api/profiles/${id(profileId)}`),
  applyProfile: (profileId: number, input: S.ApplyInput) =>
    request<S.ApplyResult>("POST", `/api/profiles/${id(profileId)}/apply`, input),

  shareGroups: () => get<S.ShareGroup[]>("/api/share-groups"),
  share: (profileId: number, groups: string[]) =>
    request<string>("POST", `/api/profiles/${id(profileId)}/share`, { groups } satisfies S.ShareRequest),
  importBundle: (input: S.ImportRequest) => request<S.SnapshotView>("POST", "/api/profiles/import", input),

  servers: () => get<S.ServerSummary[]>("/api/servers"),
  server: (guildId: string, refresh = false) =>
    get<S.ServerDetail>(`/api/servers/${id(guildId)}${refresh ? "?refresh=true" : ""}`),
  editServer: (guildId: string, edit: S.MemberEdit) => request<void>("PATCH", `/api/servers/${id(guildId)}`, edit),
  saveLayout: (guildId: string, input: S.LayoutInput) =>
    request<S.LayoutView[]>("POST", `/api/servers/${id(guildId)}/layouts`, input),
  applyLayout: (guildId: string, layoutId: number, exclude: string[] = []) =>
    request<S.ApplyResult>(
      "POST",
      `/api/servers/${id(guildId)}/layouts/${id(layoutId)}/apply`,
      { exclude } satisfies S.LayoutApplyInput,
    ),
  deleteLayout: (guildId: string, layoutId: number) =>
    request<void>("DELETE", `/api/servers/${id(guildId)}/layouts/${id(layoutId)}`),
  applyProfileToServer: (guildId: string, profileId: number, exclude: string[] = []) =>
    request<S.ApplyResult>(
      "POST",
      `/api/servers/${id(guildId)}/apply-profile/${id(profileId)}`,
      { exclude } satisfies S.LayoutApplyInput,
    ),

  account: () => get<S.AccountView>("/api/account"),
  revokeSession: (sessionId: number) => request<void>("DELETE", `/api/account/sessions/${id(sessionId)}`),
  setToken: (token: string, acceptRisk: boolean) =>
    request<S.TokenState>("PUT", "/api/user-token", { token, accept_risk: acceptRisk }),
  removeToken: () => request<S.TokenState>("DELETE", "/api/user-token"),
  deleteAccount: () => request<S.AccountDeleted>("DELETE", "/api/account"),

  console: (input: S.ConsoleRequest) => request<S.ConsoleResult>("POST", "/api/console", input),
  analytics: (days: number) => get<S.DashboardMetrics>(`/api/admin/analytics?days=${id(days)}`),
};

/** The message to show for any thrown value. */
export function errorMessage(error: unknown): string {
  if (
    error instanceof ApiError &&
    error.status === 429 &&
    error.retryAfter !== null &&
    !/try again in \d+/i.test(error.message)
  ) {
    return `${error.message} Try again in ${Math.ceil(error.retryAfter)} seconds.`;
  }
  return error instanceof Error ? error.message : "Something went wrong.";
}
