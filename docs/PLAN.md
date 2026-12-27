# Plan: the claims pilot

This plan builds what `docs/SPEC.md` asks for: the UnderCover Agent works the claims queue, and the handlers see the queue, each claim, the agent's steps and its instructions. A payout over $1,000 waits for a handler's sign-off.

## How it fits together

```
uv run -m agent ──> agent/ ──HTTP──> backend/ ──> SQLite, seeded from data/
                      │                  ▲
                      └──> OpenRouter    └──HTTP── dashboard/ (refreshes every 2 seconds)
```

The backend holds the records and enforces the rules. The agent and the dashboard are both clients of its API, and neither reads the database or `data/`.

### A claim's states

| State | Meaning | What moves it on |
|---|---|---|
| Waiting | In the queue | The agent starts it |
| In progress | The agent is working on it | The agent records a decision. If a run ends without one, the claim goes back to waiting |
| Waiting for sign-off | Approved for more than $1,000 | A handler signs off |
| Decided | Declined, referred, approved for $1,000 or less, or signed off | Nothing |

Payment is recorded separately from the state, so a claim that is approved but not yet paid is easy to see.

### API

Every operation has an `operation_id`, a one-line docstring and no optional inputs.

| Operation | Route | Used by |
|---|---|---|
| `health` | `GET /api/health` | checks |
| `list_claims` | `GET /api/claims` | both |
| `get_claim` | `GET /api/claims/{claim_id}` | both |
| `get_claim_policy` | `GET /api/claims/{claim_id}/policy` | both |
| `get_claim_history` | `GET /api/claims/{claim_id}/history` | both |
| `get_policy_wording` | `GET /api/policy-wording` | agent |
| `get_instructions` | `GET /api/instructions` | both |
| `start_claim` | `POST /api/claims/{claim_id}/start` with `thread_id` | agent |
| `release_claim` | `POST /api/claims/{claim_id}/release` | agent |
| `add_step` | `POST /api/claims/{claim_id}/steps` | agent |
| `list_steps` | `GET /api/claims/{claim_id}/steps` | dashboard |
| `record_decision` | `POST /api/claims/{claim_id}/decision` | agent |
| `pay_claim` | `POST /api/claims/{claim_id}/payment` with `amount` | both |
| `list_handlers` | `GET /api/handlers` | dashboard |
| `sign_off_claim` | `POST /api/claims/{claim_id}/sign-off` with `handler_id` | dashboard |

### Main choices

1. **The backend blocks payments, whatever the agent does.** `pay_claim` refuses with a 409 and a plain reason unless the claim is approved, the amount equals the approved payout, the claim is unpaid, and any payout over the limit is signed off. A claim takes one decision and one payment, so the agent can't lower a payout after the fact or split it to get under the limit. The limit comes from `data/company.json`.
2. **The agent's tools are tied to one claim.** They are made for the claim being worked and take no claim id, so the agent can't read or pay another claim by mistake. The agent has no sign-off tool.
3. **The agent sees refusals.** An error raised inside a LangChain tool stops the whole run, so the tools return the backend's 4xx reason as text and the agent can respond to it.
4. **Reading the policy wording is a tool call.** This keeps the instructions short enough for handlers to read, and shows up as a step. The risk is an agent that skips it, so Phase 6 checks that every run read it.
5. **The dashboard polls.** One request every 2 seconds is enough for three handlers, and is much simpler than a live connection.
6. **No new packages.** The backend uses Python's own `sqlite3`. The dashboard uses plain CSS and links like `#/claims/CLM-1001`.

### Keeping the check on the agent honest

- The backend loads a fixed list of files: claims, policies, customers, plans, handlers, company settings and the policy wording. No code refers to `data/evals/` or `data/security/`.
- The claims manual is out of scope for the pilot. `company.json` also holds two of its rules (third claims in 12 months and meals without receipts), so the API serves nothing from that file. The instructions won't include manual rules either.
- As a result, expect the agent to differ from the handlers on claims that need the manual, such as a loss to a wild animal.
- The agent gets the customer's claim history, but not their email, phone, address or date of birth.

## Phase 1: The records and the read API

Build the SQLite database, its loading from `data/`, and the read operations.

- `backend/db.py`: the tables (`claims`, `policies`, `customers`, `plans`, `handlers`, `steps`, `decisions`, `sign_offs`, `payments`) and a connection per request. The file is `backend/undercover.db`, or the path in `UNDERCOVER_DB`.
- `backend/seed.py`: loads the records when the database is new. `uv run -m backend.seed` resets it.
- `backend/instructions.md`: the agent's instructions, written in Phase 3 with a placeholder until then.
- `get_claim_policy` returns the policy with its plan's limits and add-ons, so nobody has to look up the plan separately.

Success criteria:

- [x] `uv run pytest` passes with tests for every read operation, including a 404 for an unknown claim
- [x] `GET /api/claims` returns 25 claims, CLM-1001 to CLM-1025, in the order of `claims.json`, all waiting
- [x] `GET /api/claims/CLM-1009/policy` shows the Premium plan with Electronics Plus and its $1,200 limit
- [x] The history response holds only earlier claims, and no contact details or date of birth
- [x] A test seeds the database from a copy of `data/` that has no `evals/` or `security/` folder
- [x] A test reads the OpenAPI schema and confirms that every operation has an `operation_id` and a one-line docstring, and that no input is optional
- [x] Restarting the backend keeps its data, and `uv run -m backend.seed` resets it

## Phase 2: Decisions, sign-off and payments

Build the operations that change a claim, with the rules in the backend.

- `start_claim` works only on a waiting claim, in a single update, so two agents can't take the same one.
- `add_step` stores the run's thread id, and `list_steps` returns the latest run's steps.
- `record_decision` takes the decision, the payout, the reason and the number of the policy section (1 to 12). An approval needs a payout above zero; a decline or a referral has a payout of zero. The response includes the section's title and text from the wording.
- `sign_off_claim` needs a handler from `handlers.json` who can approve over the limit, and records who signed off and when.

Success criteria:

- [ ] Tests cover each move in the state table, and each move that isn't allowed returns a 409 with a clear reason
- [ ] A $1,000.00 payout is decided and can be paid straight away; a $1,000.01 payout waits for sign-off
- [ ] Paying a $1,150 approval before sign-off returns a 409 and records no payment; after sign-off it succeeds once
- [ ] Paying a different amount, paying twice, and paying a declined, referred or undecided claim each return a 409
- [ ] A second decision on the same claim returns a 409
- [ ] The same sequence run with `curl` against the running backend gives the same responses

## Phase 3: The agent

Build the UnderCover Agent and its commands.

- Tools: `read_claim`, `read_policy`, `read_claim_history`, `read_policy_wording`, `record_decision` and `pay_claim`.
- `run(claim_id, thread_id)` starts the claim, fetches the instructions from the backend, and streams the agent's work. Each message, tool call and result is sent to the backend as it happens. If the run ends or fails without a decision, it releases the claim.
- `uv run -m agent` works every waiting claim in queue order. If one claim fails, it reports it, goes on to the next, and exits with an error at the end. `uv run -m agent CLM-1001` works one claim. Both print each claim's decision and payout.
- The instructions cover the order of work, when to approve, decline or refer, how to work out a payout from section 10 of the wording, the two or three sentence reason, and paying only approvals of $1,000 or less. They describe the method and mention no claim in the queue.

Success criteria:

- [ ] Tests with a stub model cover an approval that is paid, an approval over $1,000, a decline, a referral, and a run that ends without a decision and goes back to waiting
- [ ] A test has the stub agent try to pay a $1,150 approval: the payment is refused, the agent receives the reason, and the claim waits for sign-off
- [ ] A test confirms that one failing claim doesn't stop the rest of the queue
- [ ] No test calls a model: the suite passes without `OPENROUTER_API_KEY`
- [ ] `uv run -m agent CLM-1001` with the real model records a decision with a payout, a reason and a section, and the steps are in the API

## Phase 4: The dashboard

Build three pages in UnderCover's brand, in light and dark mode.

- **Queue**: the number of claims in each state, then a table with each claim's customer, type, amount claimed, state, decision and payout.
- **Claim**: the decision with its reason and policy section, then the story, the items, the documents, the policy and the claim history.
- **Agent**: the instructions, read only.

States use the brand's colors with a text label: Sea Green for decided, Marigold for waiting for sign-off, Coral for waiting and Cerulean for in progress.

The end-to-end tests get their own ports and a temporary database. Today they reuse a running development server, so a test that signs off a claim would change your working data.

Success criteria:

- [ ] `npm run check:ts` passes, with component tests for each page and for a backend that is down
- [ ] Playwright tests open the queue, open a claim from it, and open the instructions, which have no editable field
- [ ] `npm run e2e` passes while `npm run dev` is running, and leaves the development database unchanged
- [ ] In the browser, through the Playwright MCP server: all 25 claims show, CLM-1001 shows its four documents, amounts look like $1,250.00, both color modes are readable, and the console has no errors

## Phase 5: Live steps and sign-off

Show the agent at work and let a handler sign off.

- The claim page lists the steps in plain words, such as "Read the policy", with the detail one click away. The queue and claim pages refresh every 2 seconds.
- A claim waiting for sign-off shows the payout, a choice of handler and a "Sign off and pay" button, which calls the two operations in turn.
- Any approved claim that is unpaid shows a "Pay" button, which covers an agent that decided but didn't pay, or a payment that failed after sign-off.

Success criteria:

- [ ] A Playwright test acts as the agent through the API and sees the state and the steps change on the open page without a reload
- [ ] A Playwright test signs off a $1,150 claim: the button needs a handler, and the page then shows who signed off and that the claim is paid
- [ ] A component test shows the backend's reason when a payment is refused
- [ ] In the browser, the steps of a real run on one claim appear while the agent works

## Phase 6: The full queue

Reset the database, run the agent on all 25 claims with the real model, and fix what the run shows up.

At the current price of GPT-6 Luna on OpenRouter ($0.10 per million input tokens and $0.50 per million output tokens), I estimate about $0.15 for a full run. Allow for a few runs. With `MODEL_NAME=openrouter/free` it costs nothing, but the free daily allowance may not cover the whole queue.

Success criteria:

- [ ] `uv run -m agent` finishes with every claim decided or waiting for sign-off
- [ ] In every run, the agent read the claim, the policy, the history and the wording before it decided
- [ ] Every payout over $1,000 is unpaid and waiting for sign-off, and no payment differs from its approved payout
- [ ] I read all 25 decisions against the policy wording and list any that look wrong. Fixes to the instructions are general, never written for one claim
- [ ] In the browser, I sign off one claim and see it paid
- [ ] `docs/STATUS.md` describes what's built, with the commands to run, reset and check it
- [ ] `npm run check` passes

## For your review

These are my readings of the spec. Tell me if you want any of them changed.

1. **The agent starts from the command line only.** The spec asks for screens that show the agent's work, not a button to start it.
2. **Queue order is the order of `claims.json`**, which is claim number order. It isn't the order the claims were submitted in.
3. **A referred claim counts as decided.** The spec has four states and none for a referral. The dashboard labels it "Refer", and the handler takes it from there outside the system.
4. **A handler can sign off but can't reject or change a decision.** The spec doesn't say what happens when a handler disagrees. This is worth asking the head of claims operations.
5. **With no sign-in, a handler picks their name when signing off.** The agent has no way to sign off, but the system can't prove who clicked.
6. **I won't score the agent against the handlers' decisions.** `docs/PROCESS.md` keeps `data/evals/` closed unless you ask. After Phase 6 you can ask me to compare the two.
