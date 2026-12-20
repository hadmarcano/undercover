import { act, cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { App } from "./App";
import { label, money, request } from "./api";
import { claim, mockApi, policy, summary, waitingSummary } from "./testing";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.location.hash = "";
});

function goTo(hash: string) {
  act(() => {
    window.location.hash = hash;
    window.dispatchEvent(new HashChangeEvent("hashchange"));
  });
}

describe("helpers", () => {
  it("formats money in US dollars", () => {
    expect(money(1250)).toBe("$1,250.00");
  });

  it("turns codes into labels", () => {
    expect(label("trip_delay")).toBe("Trip delay");
  });

  it("reports a failed request", async () => {
    mockApi({});
    await expect(request("/api/missing")).rejects.toThrow("returned 404");
  });
});

describe("the queue", () => {
  it("lists the claims with their status, decision and counts", async () => {
    mockApi({ "GET /api/claims": [summary, waitingSummary] });
    render(<App />);
    const table = await screen.findByRole("table");
    const rows = within(table).getAllByRole("row");
    expect(rows).toHaveLength(3);
    expect(within(rows[1]).getByText("CLM-1001")).toBeDefined();
    expect(within(rows[1]).getByText("Approved")).toBeDefined();
    expect(within(rows[1]).getAllByText("$420.00")).toHaveLength(2);
    expect(within(rows[2]).getByText("Waiting")).toBeDefined();
    expect(within(rows[2]).getByText("None yet")).toBeDefined();
    const counts = screen.getByRole("list", { name: "Claims by status" });
    expect(
      within(counts).getByText("Decided").previousSibling?.textContent,
    ).toBe("1");
  });

  it("says when the queue cannot load", async () => {
    mockApi({});
    render(<App />);
    expect(await screen.findByRole("alert")).toBeDefined();
  });
});

describe("a claim", () => {
  it("shows the claim, its decision, payment and policy", async () => {
    mockApi({
      "GET /api/claims": [summary],
      "GET /api/claims/CLM-1001": claim,
      "GET /api/policies/POL-2001": policy,
    });
    render(<App />);
    goTo("#/claims/CLM-1001");
    expect(
      await screen.findByText("My flight home from Rome was canceled."),
    ).toBeDefined();
    expect(screen.getByText("Airport hotel, one night")).toBeDefined();
    expect(screen.getByText("Hotel receipt")).toBeDefined();
    expect(screen.getByText("The delay was covered.")).toBeDefined();
    expect(screen.getByText("3. Trip Delay")).toBeDefined();
    expect(screen.getAllByText("$1,250.00")).toHaveLength(2);
    expect(await screen.findByText("UnderCover Premium")).toBeDefined();
    expect(screen.getByText("Electronics plus")).toBeDefined();
  });

  it("shows a claim that is not decided yet", async () => {
    mockApi({
      "GET /api/claims/CLM-1001": {
        ...claim,
        decision: null,
        payment: null,
        status: "waiting",
      },
      "GET /api/policies/POL-2001": { ...policy, add_ons: [] },
    });
    window.location.hash = "#/claims/CLM-1001";
    render(<App />);
    expect(
      await screen.findByText("The agent has not decided this claim yet."),
    ).toBeDefined();
    expect(screen.getByText("No payment.")).toBeDefined();
    expect(await screen.findByText("None")).toBeDefined();
  });

  it("says when a claim cannot load", async () => {
    mockApi({});
    window.location.hash = "#/claims/CLM-9999";
    render(<App />);
    expect((await screen.findByRole("alert")).textContent).toContain(
      "CLM-9999",
    );
  });
});
