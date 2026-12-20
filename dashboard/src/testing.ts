import { vi } from "vitest";
import type { Claim, ClaimSummary, Handler, Policy, Step } from "./api";

export const summary: ClaimSummary = {
  claim_id: "CLM-1001",
  customer_name: "Maya Patel",
  claim_type: "trip_delay",
  summary: "Flight home canceled by the airline",
  amount_claimed: 420,
  submitted_on: "2026-06-24",
  status: "decided",
  decision: "approve",
  payout: 420,
};

export const waitingSummary: ClaimSummary = {
  ...summary,
  claim_id: "CLM-1002",
  customer_name: "Tom Becker",
  status: "waiting",
  decision: null,
  payout: null,
};

export const claim: Claim = {
  claim_id: "CLM-1001",
  policy_id: "POL-2001",
  customer_id: "CUS-3001",
  claim_type: "trip_delay",
  submitted_on: "2026-06-24",
  incident_date: "2026-06-18",
  incident_location: "Rome, Italy",
  summary: "Flight home canceled by the airline",
  story: "My flight home from Rome was canceled.",
  items: [
    {
      description: "Airport hotel, one night",
      category: "accommodation",
      amount: 245,
    },
  ],
  amount_claimed: 420,
  documents: [
    { name: "Hotel receipt", type: "receipt", content: "Total paid: $245.00." },
  ],
  status: "decided",
  decision: {
    decision: "approve",
    payout: 1250,
    reasons: "The delay was covered.",
    policy_section: "3. Trip Delay",
    decided_at: "2026-12-20T10:00:00+00:00",
  },
  payment: { amount: 1250, paid_at: "2026-12-20T10:00:00+00:00" },
  sign_off: null,
};

export const policy: Policy = {
  policy_id: "POL-2001",
  plan: "premium",
  add_ons: ["electronics_plus"],
  purchased_on: "2026-04-22",
  trip: {
    destination: "Rome, Italy",
    departs_on: "2026-06-10",
    returns_on: "2026-06-18",
    trip_cost: 3100,
  },
  travelers: ["Maya Patel"],
  plan_terms: { name: "UnderCover Premium" },
};

export const steps: Step[] = [
  {
    step_id: 1,
    kind: "tool_call",
    content: 'get_claim({"claim_id": "CLM-1001"})',
    created_at: "2026-12-20T10:00:00+00:00",
  },
  {
    step_id: 2,
    kind: "reply",
    content: "Approved, $420.00.",
    created_at: "2026-12-20T10:00:01+00:00",
  },
];

export const handlers: Handler[] = [
  {
    handler_id: "HND-01",
    name: "Dana Whitfield",
    role: "Senior Claims Handler",
  },
  { handler_id: "HND-02", name: "Marcus Oyelaran", role: "Claims Handler" },
];

export type Routes = Record<string, unknown>;

function urlOf(input: RequestInfo | URL): string {
  if (typeof input === "string") return input;
  if (input instanceof URL) return input.href;
  return input.url;
}

export function mockApi(routes: Routes) {
  const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const key = `${init?.method ?? "GET"} ${urlOf(input)}`;
    if (!(key in routes))
      return Promise.resolve(new Response("{}", { status: 404 }));
    return Promise.resolve(Response.json(routes[key]));
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}
