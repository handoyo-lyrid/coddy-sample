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
