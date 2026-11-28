# 053: A search over what was said in the videos

## Goal
A new component `frontend/src/Search.tsx` lets a person search the transcripts of their videos: a field, a Search button, and the matching pieces of speech, each showing the video's file name, the time and the words. Pressing a match tells the page which video to open and where. The next task puts it into the library.

## Context
- `frontend/src/moments.ts` has `searchTranscripts(query)` and the types `SearchResults` (`items`, `total`) and `SearchHit` (`video_id`, `filename`, `start_seconds`, `end_seconds`, `text`). The backend returns at most 20 matches, best first, and in `total` how many match in all. `frontend/src/clips.ts` has `formatPosition(seconds)`, which writes `1:08.0`.
- Follow `frontend/src/ClipEditor.tsx` in style: the API function comes in as a prop with the real one as default, so tests pass a fake; a failure is shown in a sentence.
- The field and the button are in a `<form>` so that Enter in the field searches too; the form's default action (reloading the page) is prevented.
- The words of a search are the person's own: they are sent to this machine's backend and nowhere else.

## Files

### Create `frontend/src/Search.tsx`
In this order.

1. The file comment, exactly:

```typescript
// Search what was said in the videos: a field, a button, and the matching pieces of speech, each of which
// opens its video at the moment the words are said. It talks to the backend only through the search
// function passed in as a prop, so the tests can pass a fake.
```

2. Imports: `useState` from `react`; the type `FormEvent` from `react`; `formatPosition` from `./clips`; `searchTranscripts` from `./moments`; the type `SearchResults` from `./moments`.

3. The props, exactly:

```typescript
/** The props of Search; the real searchTranscripts is the default. */
interface SearchProps {
  /** Called with the video's id and a position in seconds when the person opens a match. */
  onOpen: (videoId: string, seconds: number) => void;
  /** Runs a search; defaults to searchTranscripts so tests can pass a fake. */
  search?: (query: string) => Promise<SearchResults>;
}
```

4. `errorMessage(error: unknown): string` with a `/** ... */` comment: `error.message` when `error` is an `Error`, otherwise `"unknown error"`.

5. The component, `export default function Search({ onOpen, search = searchTranscripts }: SearchProps)`, with the comment `/** A search field over the transcripts, with the best matches under it. */` above it.
- State, each with a short comment at the end of its line: `query` (string, empty), `results` (`SearchResults | null`, null until the first search), `busy` (boolean), `error` (string or null).
- `onSubmit(event: FormEvent<HTMLFormElement>)`, async: first `event.preventDefault()`, with the comment `// The form is only a way to search with the Enter key; the page must not reload.` above it. `text = query.trim()`; return when it is empty. Set `busy` true and `error` null; `setResults(await search(text))`; when that throws, `setError(errorMessage(caught))`; set `busy` false at the end in every case (`finally`).
- It returns exactly this:

```tsx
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
```

### Change `frontend/src/styles.css`
Add this block at the end of the file, after the last rule, with one empty line before it. Exactly:

```css
/* Search over what was said (Search.tsx) */

.search form {
  display: flex;
  flex-wrap: wrap;
  align-items: end;
  gap: 0.5rem 1rem;
  margin: 1rem 0;
}

.search label {
  display: flex;
  flex-direction: column;
  flex: 1 1 16rem;
  font-size: 0.9rem;
}

.search input {
  font: inherit;
}

.search-results {
  list-style: none;
  margin: 0 0 1rem;
  padding: 0;
}

/* Each match is one button as wide as the list, so the whole line can be pressed. */
.search-results button {
  display: flex;
  flex-direction: column;
  width: 100%;
  padding: 0.4rem 0.5rem;
  border: none;
  border-top: 1px solid color-mix(in srgb, currentColor 20%, transparent);
  background: none;
  color: inherit;
  font: inherit;
  text-align: left;
  cursor: pointer;
}

.search-where {
  font-size: 0.9rem;
}
```

### Create `frontend/src/Search.test.tsx`
Exactly this content:

```tsx
import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import Search from "./Search";
import type { SearchHit, SearchResults } from "./moments";
import { ApiError } from "./videos";

/** A match in beach.mov at the given position. */
function hit(start: number, text: string, videoId = "v1", filename = "beach.mov"): SearchHit {
  return { video_id: videoId, filename, start_seconds: start, end_seconds: start + 2, text };
}

/** Render the search with a fake that answers with these results; returns the fake and onOpen. */
function renderSearch(answer: SearchResults | (() => Promise<SearchResults>)) {
  const onOpen = vi.fn();
  const search = vi.fn(typeof answer === "function" ? answer : async () => answer);
  render(<Search onOpen={onOpen} search={search} />);
  return { onOpen, search };
}

/** Type the query into the field and press Search. */
function searchFor(query: string) {
  fireEvent.change(screen.getByLabelText("Search what was said"), { target: { value: query } });
  fireEvent.click(screen.getByRole("button", { name: "Search" }));
}

describe("Search", () => {
  it("cannot search before something is typed", () => {
    renderSearch({ items: [], total: 0 });
    expect((screen.getByRole("button", { name: "Search" }) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.change(screen.getByLabelText("Search what was said"), { target: { value: "   " } });
    expect((screen.getByRole("button", { name: "Search" }) as HTMLButtonElement).disabled).toBe(true);
  });

  it("searches for the trimmed words and shows each match with its video, time and words", async () => {
    const { search } = renderSearch({ items: [hit(3, "Look at the dolphins!"), hit(68, "Dolphins again", "v2", "boat.mov")], total: 2 });
    searchFor("  dolphins ");
    expect(await screen.findByText("beach.mov at 0:03.0")).toBeTruthy();
    expect(search).toHaveBeenCalledWith("dolphins");
    expect(screen.getByText('"Look at the dolphins!"')).toBeTruthy();
    expect(screen.getByText("boat.mov at 1:08.0")).toBeTruthy();
    expect(screen.queryByText(/Showing the best/)).toBeNull();
  });

  it("opens the video of a match at the moment the words are said", async () => {
    const { onOpen } = renderSearch({ items: [hit(68, "Dolphins again", "v2", "boat.mov")], total: 1 });
    searchFor("dolphins");
    fireEvent.click(await screen.findByRole("button", { name: "Open boat.mov at 1:08.0" }));
    expect(onOpen).toHaveBeenCalledWith("v2", 68);
  });

  it("searches when Enter is pressed in the field", async () => {
    const { search } = renderSearch({ items: [], total: 0 });
    fireEvent.change(screen.getByLabelText("Search what was said"), { target: { value: "cake" } });
    fireEvent.submit(screen.getByLabelText("Search what was said").closest("form") as HTMLFormElement);
    await waitFor(() => expect(search).toHaveBeenCalledWith("cake"));
  });

  it("says so when nobody says it", async () => {
    renderSearch({ items: [], total: 0 });
    searchFor("penguins");
    expect(await screen.findByText("Nobody says that in any video.")).toBeTruthy();
  });

  it("says how many matches there are when it shows only the best", async () => {
    renderSearch({ items: [hit(1, "happy birthday")], total: 31 });
    searchFor("happy");
    expect(await screen.findByText("Showing the best 1 of 31 matches.")).toBeTruthy();
  });

  it("shows why a search failed", async () => {
    renderSearch(async () => {
      throw new ApiError(422, "query is empty");
    });
    searchFor("x");
    expect(await screen.findByText("The search failed: query is empty")).toBeTruthy();
  });
});
```

## Constraints
- TypeScript, React 19, Vitest with Testing Library. No new dependencies.
- Do not create or change any file other than the three named above and your report. In particular do not change `Library.tsx`.
- Lines in the given code may be longer than 110 characters. Keep them as given.

## Settings
- runMinutes: 9
- reason: this machine has no dispatcher, so the supervisor starts the coder in the foreground, and its tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order.

- `docker compose build frontend-test`: exit code 0.
- `docker compose run --rm frontend-test`: exit code 0, and the output contains `136 passed`. (Before this task it reports `129 passed`.)
- `docker compose run --rm frontend-test npm run typecheck`: exit code 0.
- `git grep --no-index -c "Search over what was said (Search.tsx)" -- frontend/src/styles.css`: prints `1`.
