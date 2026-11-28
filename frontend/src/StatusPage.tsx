// The system status view: one row each for the backend, the database and the object storage.

import { useCallback, useEffect, useState } from "react";

import { loadStatus } from "./health";
import type { StatusRow } from "./health";

/** How often the status is asked for again, in milliseconds. */
export const REFRESH_MILLISECONDS = 10000;

/** The props of StatusPage; the real function from health.ts is the default. */
interface StatusPageProps {
  load?: () => Promise<StatusRow[]>;
}

/** The text for one row's state: "OK", "Unknown" or the error, with its detail when there is one. */
function stateText(row: StatusRow): string {
  if (row.state === "ok") {
    return "OK";
  }
  if (row.state === "unknown") {
    return "Unknown";
  }
  return row.detail ? `Error (${row.detail})` : "Error";
}

/** The system status view; loads once when it appears, again every REFRESH_MILLISECONDS and when the button is pressed. */
export default function StatusPage({ load = loadStatus }: StatusPageProps) {
  const [rows, setRows] = useState<StatusRow[] | null>(null);

  const refresh = useCallback(async () => {
    const result = await load();
    setRows(result);
  }, [load]);

  useEffect(() => {
    refresh();
    const interval = setInterval(refresh, REFRESH_MILLISECONDS);
    return () => clearInterval(interval);
  }, [refresh]);

  return (
    <section>
      <h2>System status</h2>
      {rows === null ? (
        <p>Checking...</p>
      ) : (
        <ul className="status-list">
          {rows.map((row) => (
            <li key={row.key} data-state={row.state}>
              <span className="status-name">{row.label}</span>
              <span className="status-state">{stateText(row)}</span>
            </li>
          ))}
        </ul>
      )}
      <button type="button" onClick={refresh}>
        Check again
      </button>
    </section>
  );
}
