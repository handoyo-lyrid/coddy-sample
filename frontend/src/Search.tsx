// Search what was said in the videos: a field, a button, and the matching pieces of speech, each of which
// opens its video at the moment the words are said. It talks to the backend only through the search
// function passed in as a prop, so the tests can pass a fake.

import { useState } from "react";
import type { FormEvent } from "react";

import { formatPosition } from "./clips";
import { searchTranscripts } from "./moments";
import type { SearchResults } from "./moments";

/** The props of Search; the real searchTranscripts is the default. */
interface SearchProps {
  /** Called with the video's id and a position in seconds when the person opens a match. */
  onOpen: (videoId: string, seconds: number) => void;
  /** Runs a search; defaults to searchTranscripts so tests can pass a fake. */
  search?: (query: string) => Promise<SearchResults>;
}

/** Turn a thrown value into a sentence: an Error's own message, anything else "unknown error". */
function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "unknown error";
}

/** A search field over the transcripts, with the best matches under it. */
export default function Search({ onOpen, search = searchTranscripts }: SearchProps) {
  const [query, setQuery] = useState(""); // What the person has typed.
  const [results, setResults] = useState<SearchResults | null>(null); // The last answer, or null until the first search.
  const [busy, setBusy] = useState(false); // True while a search is running.
  const [error, setError] = useState<string | null>(null); // Why the last search failed, or null.

  const onSubmit = async (event: FormEvent<HTMLFormElement>) => {
    // The form is only a way to search with the Enter key; the page must not reload.
    event.preventDefault();
    const text = query.trim();
    if (text === "") return;
    setBusy(true);
    setError(null);
    try {
      setResults(await search(text));
    } catch (caught) {
      setError(errorMessage(caught));
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="search">
      <form onSubmit={onSubmit}>
        <label>
          Search what was said
          <input type="search" maxLength={200} value={query} onChange={(event) => setQuery(event.target.value)} />
        </label>
        <button type="submit" disabled={busy || query.trim() === ""}>Search</button>
      </form>
      {error !== null && <p className="load-error">The search failed: {error}</p>}
      {results !== null && results.items.length === 0 && <p>Nobody says that in any video.</p>}
      {results !== null && results.items.length > 0 && (
        <ul className="search-results">
          {results.items.map((hit) => (
            <li key={`${hit.video_id}-${hit.start_seconds}`}>
              <button
                type="button"
                aria-label={`Open ${hit.filename} at ${formatPosition(hit.start_seconds)}`}
                onClick={() => onOpen(hit.video_id, hit.start_seconds)}
              >
                <span className="search-where">
                  {hit.filename} at {formatPosition(hit.start_seconds)}
                </span>
                <span className="search-words">"{hit.text}"</span>
              </button>
            </li>
          ))}
        </ul>
      )}
      {results !== null && results.total > results.items.length && (
        <p>Showing the best {results.items.length} of {results.total} matches.</p>
      )}
    </section>
  );
}
