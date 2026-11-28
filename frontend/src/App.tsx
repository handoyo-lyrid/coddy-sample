// The page shell: the product name, two buttons that choose the view, and the two views.

import { useState } from "react";
import type { ReactNode } from "react";

import Library from "./Library";
import StatusPage from "./StatusPage";

/** The views a person can switch between. */
type View = "library" | "status";

/** The two views. Tests pass stand-ins; the app uses the real components. */
interface AppProps {
  library?: ReactNode;
  status?: ReactNode;
}

/**
 * The page shell. The library is shown first; a person switches with the two buttons.
 * Both views stay mounted at all times and the one not chosen is only hidden with the
 * `hidden` attribute, so an upload that is running in the library keeps its progress
 * lines while a person looks at the status view.
 */
export default function App({ library = <Library />, status = <StatusPage /> }: AppProps) {
  const [view, setView] = useState<View>("library");

  return (
    <main>
      <h1>Moments</h1>
      <nav>
        <button type="button" aria-pressed={view === "library"} onClick={() => setView("library")}>
          Library
        </button>
        <button type="button" aria-pressed={view === "status"} onClick={() => setView("status")}>
          System status
        </button>
      </nav>
      <div data-view="library" hidden={view !== "library"}>
        {library}
      </div>
      <div data-view="status" hidden={view !== "status"}>
        {status}
      </div>
    </main>
  );
}
