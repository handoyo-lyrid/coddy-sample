// Reads the backend's health check and turns it into the rows the status view shows.
/**
 * The state of one check: `ok` means reachable, `error` means the check failed, `unknown` means it
 * could not be asked, because the backend itself did not answer or its answer did not mention it.
 */
export type CheckState = "ok" | "error" | "unknown";

/**
 * One row of the status view.
 *
 * `detail` is the reason for an error (the backend reports the name of the exception class; for the
 * backend itself it is `unreachable`) and null otherwise.
 */
export interface StatusRow {
  key: "backend" | "database" | "storage";
  label: string;
  state: CheckState;
  detail: string | null;
}

/**
 * The rows shown when the backend cannot be reached or its answer cannot be understood: the backend
 * is an error, and the other two are unknown, because only the backend can tell.
 */
function unreachableRows(): StatusRow[] {
  return [
    { key: "backend", label: "Backend", state: "error", detail: "unreachable" },
    { key: "database", label: "Database", state: "unknown", detail: null },
    { key: "storage", label: "Object storage", state: "unknown", detail: null },
  ];
}

/**
 * Turn one entry of the answer's `checks` into a row. Anything that does not have the expected shape
 * gives `unknown`.
 */
function checkRow(key: "database" | "storage", label: string, check: unknown): StatusRow {
  if (typeof check !== "object" || check === null || Array.isArray(check)) {
    return { key, label, state: "unknown", detail: null };
  }
  const record = check as Record<string, unknown>;
  if (record.status === "ok") {
    return { key, label, state: "ok", detail: null };
  }
  if (record.status === "error") {
    const detail = record.detail;
    return { key, label, state: "error", detail: typeof detail === "string" ? detail : null };
  }
  return { key, label, state: "unknown", detail: null };
}

/**
 * Fetch `/api/health` and return the three rows.
 *
 * It never throws: every failure gives the unreachable rows. It reads the body whatever the HTTP
 * status is, because the backend answers 503 with a normal body when a check fails.
 */
export async function loadStatus(fetchFn: typeof fetch = fetch): Promise<StatusRow[]> {
  try {
    const response = await fetchFn("/api/health", { headers: { Accept: "application/json" } });
    const body: unknown = await response.json();
    if (typeof body !== "object" || body === null || Array.isArray(body)) {
      return unreachableRows();
    }
    const checks = (body as Record<string, unknown>).checks;
    if (typeof checks !== "object" || checks === null || Array.isArray(checks)) {
      return unreachableRows();
    }
    const checksRecord = checks as Record<string, unknown>;
    return [
      { key: "backend", label: "Backend", state: "ok", detail: null },
      checkRow("database", "Database", checksRecord.database),
      checkRow("storage", "Object storage", checksRecord.storage),
    ];
  } catch {
    return unreachableRows();
  }
}
