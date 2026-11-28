import { useState } from "react";

import { fireEvent, render, screen } from "@testing-library/react";

import App from "./App";

/** A stand-in view that remembers how often its button was pressed. */
function Counter() {
  const [count, setCount] = useState(0);
  return (
    <button type="button" onClick={() => setCount(count + 1)}>
      pressed {count} times
    </button>
  );
}

/** Whether the view with this name is hidden. The name is the `data-view` value of its wrapper. */
function isHidden(container: HTMLElement, name: string): boolean {
  const wrapper = container.querySelector(`[data-view="${name}"]`);
  if (wrapper === null) {
    throw new Error(`no wrapper for the view ${name}`);
  }
  return wrapper.hasAttribute("hidden");
}

describe("App", () => {
  it("shows the product name and the library first", () => {
    const { container } = render(<App library={<p>library view</p>} status={<p>status view</p>} />);
    expect(screen.getByRole("heading", { name: "Moments" })).toBeTruthy();
    expect(isHidden(container, "library")).toBe(false);
    expect(isHidden(container, "status")).toBe(true);
    expect(screen.getByRole("button", { name: "Library" }).getAttribute("aria-pressed")).toBe("true");
    expect(screen.getByRole("button", { name: "System status" }).getAttribute("aria-pressed")).toBe("false");
  });

  it("puts each view inside its own wrapper", () => {
    const { container } = render(<App library={<p>library view</p>} status={<p>status view</p>} />);
    expect(container.querySelector('[data-view="library"]')?.textContent).toBe("library view");
    expect(container.querySelector('[data-view="status"]')?.textContent).toBe("status view");
  });

  it("switches to the status view and back", () => {
    const { container } = render(<App library={<p>library view</p>} status={<p>status view</p>} />);
    fireEvent.click(screen.getByRole("button", { name: "System status" }));
    expect(isHidden(container, "library")).toBe(true);
    expect(isHidden(container, "status")).toBe(false);
    expect(screen.getByRole("button", { name: "System status" }).getAttribute("aria-pressed")).toBe("true");
    expect(screen.getByRole("button", { name: "Library" }).getAttribute("aria-pressed")).toBe("false");
    fireEvent.click(screen.getByRole("button", { name: "Library" }));
    expect(isHidden(container, "library")).toBe(false);
    expect(isHidden(container, "status")).toBe(true);
  });

  it("keeps the library as it was while the status view is shown", () => {
    render(<App library={<Counter />} status={<p>status view</p>} />);
    fireEvent.click(screen.getByText("pressed 0 times"));
    expect(screen.getByText("pressed 1 times")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "System status" }));
    fireEvent.click(screen.getByRole("button", { name: "Library" }));
    expect(screen.getByText("pressed 1 times")).toBeTruthy();
  });
});
