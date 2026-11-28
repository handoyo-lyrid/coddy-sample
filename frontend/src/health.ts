export type CheckState = "ok" | "error" | "unknown";

export interface StatusRow {
  key: "backend" | "database" | "storage";
  label: string;
  state: CheckState;
  detail: string | null;
}

function unreachableRows(): StatusRow[] {
  return [
    { key: "backend", label: "Backend", state: "error", detail: "unreachable" },
    { key: "database", label: "Database", state: "unknown", detail: null },
    { key: "storage", label: "Object storage", state: "unknown", detail: null },
  ];
}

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
