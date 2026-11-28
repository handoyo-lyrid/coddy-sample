import { useCallback, useEffect, useState } from "react";

import { loadStatus } from "./health";
import type { StatusRow } from "./health";

interface AppProps {
  load?: () => Promise<StatusRow[]>;
}

function stateText(row: StatusRow): string {
  if (row.state === "ok") {
    return "OK";
  }
  if (row.state === "unknown") {
    return "Unknown";
  }
  return row.detail ? `Error (${row.detail})` : "Error";
}

export default function App({ load = loadStatus }: AppProps) {
  const [rows, setRows] = useState<StatusRow[] | null>(null);

  const refresh = useCallback(async () => {
    const result = await load();
    setRows(result);
  }, [load]);

  useEffect(() => {
    refresh();
    const interval = setInterval(refresh, 10000);
    return () => clearInterval(interval);
  }, [refresh]);

  return (
    <main>
      <h1>Moments</h1>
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
    </main>
  );
}
