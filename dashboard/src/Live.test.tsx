import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
} from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { App } from "./App";
import type { Claim } from "./api";
import {
  claim,
  handlers,
  mockApi,
  policy,
  steps,
  summary,
  waitingSummary,
  type Routes,
} from "./testing";

beforeEach(() => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  window.location.hash = "";
});

async function wait(ms: number) {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(ms);
  });
}

const inProgress: Claim = {
  ...claim,
  status: "in_progress",
  decision: null,
  payment: null,
};

const awaiting: Claim = {
  ...claim,
  status: "awaiting_sign_off",
  payment: null,
  decision: {
    decision: "approve",
    payout: 1500,
    reasons: "The surgery was covered.",
    policy_section: "7. Emergency Medical",
    decided_at: "2026-12-20T10:00:00+00:00",
  },
};

function claimRoutes(current: Claim): Routes {
  return {
    "GET /api/claims/CLM-1001": current,
    "GET /api/policies/POL-2001": policy,
    "GET /api/claims/CLM-1001/steps": [],
    "GET /api/handlers": handlers,
  };
}

it("shows the agent's steps as they arrive, then the decision", async () => {
  const routes = claimRoutes(inProgress);
  routes["GET /api/claims/CLM-1001/steps"] = steps.slice(0, 1);
  mockApi(routes);
  window.location.hash = "#/claims/CLM-1001";
  render(<App />);
  expect(await screen.findByText("Called")).toBeDefined();
  expect(screen.queryByText("Replied")).toBeNull();

  routes["GET /api/claims/CLM-1001/steps"] = [
    ...steps,
    {
      step_id: 3,
      kind: "tool_result",
      content: `get_policy_wording: ${"x".repeat(700)}`,
      created_at: "2026-12-20T10:00:02+00:00",
    },
  ];
  routes["GET /api/claims/CLM-1001"] = claim;
  await wait(2000);
  expect(await screen.findByText("Replied")).toBeDefined();
  expect(screen.getByText("Approved, $420.00.")).toBeDefined();
  expect(screen.getByText("get_policy_wording")).toBeDefined();
  expect(await screen.findByText("The delay was covered.")).toBeDefined();
});

it("says when the agent has not worked on a claim", async () => {
  mockApi(claimRoutes({ ...inProgress, status: "waiting" }));
  window.location.hash = "#/claims/CLM-1001";
  render(<App />);
  expect(
    await screen.findByText("The agent has not worked on this claim yet."),
  ).toBeDefined();
});

it("lets a handler sign off a payout over the limit", async () => {
  const routes = claimRoutes(awaiting);
  const signedOff: Claim = {
    ...awaiting,
    status: "decided",
    payment: { amount: 1500, paid_at: "2026-12-20T11:00:00+00:00" },
    sign_off: {
      handler_id: "HND-01",
      name: "Dana Whitfield",
      signed_off_at: "2026-12-20T11:00:00+00:00",
    },
  };
  routes["POST /api/claims/CLM-1001/sign-off"] = signedOff;
  const fetchMock = mockApi(routes);
  window.location.hash = "#/claims/CLM-1001";
  render(<App />);
  expect(
    await screen.findByText("Held until a handler signs off."),
  ).toBeDefined();
  const button = screen.getByRole("button", { name: "Sign off and pay" });
  expect(button.hasAttribute("disabled")).toBe(true);
  await screen.findByRole("option", { name: "Dana Whitfield" });
  fireEvent.change(screen.getByLabelText("Handler"), {
    target: { value: "HND-01" },
  });
  routes["GET /api/claims/CLM-1001"] = signedOff;
  fireEvent.click(button);
  expect(
    await screen.findByText(/after sign-off by Dana Whitfield/),
  ).toBeDefined();
  expect(screen.queryByRole("button", { name: "Sign off and pay" })).toBeNull();
  const call = fetchMock.mock.calls.find(([, init]) => init?.method === "POST");
  expect(call?.[1]?.body).toBe(JSON.stringify({ handler_id: "HND-01" }));
});

it("says when a sign-off fails", async () => {
  mockApi(claimRoutes(awaiting));
  window.location.hash = "#/claims/CLM-1001";
  render(<App />);
  await screen.findByRole("option", { name: "Dana Whitfield" });
  fireEvent.change(screen.getByLabelText("Handler"), {
    target: { value: "HND-01" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Sign off and pay" }));
  expect((await screen.findByRole("alert")).textContent).toContain(
    "did not go through",
  );
});

it("refreshes the queue on its own", async () => {
  const routes: Routes = { "GET /api/claims": [waitingSummary] };
  mockApi(routes);
  render(<App />);
  expect(
    await screen.findByText("Waiting", { selector: ".chip" }),
  ).toBeDefined();
  routes["GET /api/claims"] = [{ ...waitingSummary, status: "decided" }];
  await wait(3000);
  expect(
    await screen.findByText("Decided", { selector: ".chip" }),
  ).toBeDefined();
  expect(summary.claim_id).toBe("CLM-1001");
});

it("shows the agent's instructions, read only", async () => {
  mockApi({ "GET /api/instructions": { content: "# The UnderCover Agent" } });
  render(<App />);
  fireEvent.click(screen.getByRole("link", { name: "Instructions" }));
  expect(await screen.findByText("# The UnderCover Agent")).toBeDefined();
  expect(screen.queryByRole("textbox")).toBeNull();
});

it("says when the instructions cannot load", async () => {
  mockApi({});
  window.location.hash = "#/instructions";
  render(<App />);
  expect(await screen.findByRole("alert")).toBeDefined();
});
