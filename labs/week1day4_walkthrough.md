# Week 1 Day 4: a walkthrough of the lab

This guide explains the code in `week1day4.ipynb`, with your own experiments and results. It follows on from the [Day 2 walkthrough](week1day2_walkthrough.md), so ideas from that lab are only recapped here.

**How to use it.** The guide is divided into numbered steps, one for each cell or small group of cells. The notebook doesn't show these numbers. To find a step in the notebook, search for the first line of its code.

| Part | Steps | What it does |
|---|---|---|
| Setting up | 1–2 | Loads the libraries and connects to OpenRouter |
| Part 1 | 3–10 | Loads 20 claims and builds a smaller prompt |
| Part 2 | 11–19 | Tests nine models in the cloud |
| Part 3 | 20–24 | Tests small models on your own computer |
| Optional | 25–27 | Cerebras, which you didn't run |
| Part 4 | 28–31 | Compares accuracy, cost and speed |
| Part 5 | 32–36 | Your own experiment: running one model many times |

## The big picture

On Day 2 we asked whether an AI model can decide insurance claims as well as UnderCover's handlers. Today's question is: **can open-weight models do it, and which gives the best mix of accuracy, cost and speed?**

An **open-weight** model is one whose files are published, so anyone with the hardware can run it. There are two ways to use one:

- **In the cloud**, through OpenRouter. You pay for each token.
- **On your own computer**, through Ollama. Each call is free, and the data never leaves your machine.

### What you found

1. **The cloud models beat the baseline, but none is ready to work alone.** Approving every claim would get 60% of decisions right. The cloud models got 70% to 85%. With the payout right too, the best was 75%.
2. **A higher price didn't buy better answers.** Kimi K3 cost the most for each claim and wasn't the most accurate.
3. **The small local models struggled.** They got 60% and 65% of decisions right, about the same as the baseline.
4. **One run isn't enough to judge a model.** Hy4.1 Flash scored 14 of 20 in its single run. Over 11 more runs it averaged 11.4, and never reached 14.
5. **The smaller prompt has a price.** It more than halves the input tokens, but leaves out what the documents say. That explains most of the claims Hy4.1 Flash gets wrong every time.
6. **The provider matters.** Without Tencent as a provider, the same model with the same prompt averaged 13.4 of 20 and not 11.4.

### How the functions fit together

Most of the code is small functions that call each other. Come back to this map if you get lost:

```text
run(model, ...)                   all 20 claims on one model
 ├─ decide(claim, model, ...)     one claim
 │   ├─ make_messages(claim)      builds the prompt
 │   │   ├─ make_wording(claim)       the policy sections this claim needs
 │   │   └─ make_user_prompt(claim)   the policy record and the claim
 │   └─ ask(model, ...)           calls the model, and tries again if needed
 ├─ score(answer, label)          compares the answer with the handler's
 │   └─ is_right(answer, label)
 └─ report(results)               prints the totals
```

`run_locally` and `run_on_cerebras` have the same shape. Only the part that calls the model changes.

<div style="page-break-before: always;"></div>

## Setting up

### Step 1: import the libraries

```python
import json
import os
import time
from pathlib import Path
from typing import Literal

import ollama
import pandas as pd
import plotly.express as px
from dotenv import load_dotenv
from openai import ContentFilterFinishReasonError, LengthFinishReasonError, OpenAI
from pydantic import BaseModel, Field, ValidationError
from tqdm.auto import tqdm
```

| Line | What it's for |
|---|---|
| `import json` | Turning JSON text into Python data, and back |
| `import os` | Reading environment variables, such as your API key |
| `import time` | Measuring how long each call takes |
| `from pathlib import Path` | Working with file and folder paths |
| `from typing import Literal` | Saying "this value must be one of these exact words" |
| `import ollama` | **New.** Talking to the Ollama app on your computer, in Part 3 |
| `import pandas as pd` | Tables of data. `pd` is a short nickname |
| `import plotly.express as px` | Drawing charts |
| `from dotenv import load_dotenv` | Loading your keys from the `.env` file |
| `from openai import ...` | `OpenAI` is the client that calls the models. The two names ending in `Error` are **new**: problems the client can report, which step 12 catches |
| `from pydantic import ...` | `BaseModel` and `Field` describe the shape of the answer. `ValidationError` is reported when an answer doesn't fit it |
| `from tqdm.auto import tqdm` | A progress bar for loops |

### Step 2: connect to OpenRouter

```python
load_dotenv(override=True)
openrouter_api_key = os.getenv("OPENROUTER_API_KEY")
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"

if openrouter_api_key:
    print("OpenRouter API key found")
else:
    print("No OpenRouter API key found. Add OPENROUTER_API_KEY to the .env file")

openrouter = OpenAI(base_url=OPENROUTER_BASE_URL, api_key=openrouter_api_key, timeout=120, max_retries=5)
```

- `load_dotenv(override=True)` reads the `.env` file. `override=True` means its values win over any already set on your computer.
- `os.getenv("OPENROUTER_API_KEY")` fetches the key, or gives `None` if it isn't there.
- `OPENROUTER_BASE_URL` is the web address of OpenRouter's API. Capitals are a convention for values that don't change.
- `if openrouter_api_key:` is true when a key was found. The code never prints the key itself.
- `OpenAI(...)` creates the client. It's OpenAI's library, but `base_url` points it at OpenRouter, which accepts the same kind of request.
  - `timeout=120` gives up on a call after 120 seconds.
  - `max_retries=5` tries again up to 5 times after a connection problem or a busy server.

<div style="page-break-before: always;"></div>

## Part 1: the data and a smaller prompt

### Step 3: functions for loading the data

```python
DATA = Path("../data")


def load(name):
    """Read one of the JSON seed files."""
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def get_sample_data(tiny=False, held_out=False):
    """Return a list of claims, and the handlers' decisions on them keyed by claim id.

    held_out=True gives the twenty-five held-out claims in place of the queue.
    tiny=True keeps the five claims marked for the tiny version of either set.
    """
    claims = load("evals/held_out_claims.json" if held_out else "claims.json")
    decisions = load("evals/held_out_decisions.json" if held_out else "evals/decisions.json")
    if tiny:
        chosen = {decision["claim_id"] for decision in decisions if decision["tiny"]}
        claims = [claim for claim in claims if claim["claim_id"] in chosen]
        decisions = [decision for decision in decisions if decision["tiny"]]
    labels = {decision["claim_id"]: decision for decision in decisions}
    return claims, labels
```

These are the same functions as on Day 2.

**`load`** reads one file.

- `DATA = Path("../data")` points to the `data` folder. `..` means "go up one folder", because the notebook is in `labs/`.
- `DATA / name` joins the folder and the file name. With a `Path`, `/` means "join", not "divide".
- `.read_text(encoding="utf-8")` reads the file as text, and `json.loads(...)` turns it into Python lists and dicts.

**`get_sample_data`** returns the claims and the handlers' decisions.

- `tiny=False, held_out=False` are default values, used when you don't pass anything.
- `"..." if held_out else "claims.json"` is a one-line `if`. It picks the held-out file when `held_out` is true, and the normal queue otherwise.
- `if tiny:` runs the next three lines only when you want the small set. They collect the ids marked `tiny`, then keep only those claims and decisions.
- `labels = {decision["claim_id"]: decision ...}` builds a dict, so `labels["CLM-1001"]` finds the handler's decision on that claim.
- `return claims, labels` hands back both.

### Step 4: load the 20 claims

```python
TINY = False

claims, labels = get_sample_data(tiny=TINY)
claims = [claim for claim in claims if labels[claim["claim_id"]]["difficulty"] != "manual"]
policies = {policy["policy_id"]: policy for policy in load("policies.json")}

print(f"{len(claims)} claims")
```

- `TINY = False` means use the full set. `True` gives a quicker, cheaper run.
- `claims, labels = get_sample_data(tiny=TINY)` catches the two results in order. There are 25 claims at this point.
- `claims = [... if ... != "manual"]` drops the 5 claims marked `manual`. `!=` means "is not equal to". Those claims need the claims manual or the customer's history, which the model doesn't have yet.
- `policies = {...}` builds a dict of policy records, keyed by policy id.
- `print(...)` shows `20 claims`.

### Step 5: count the handlers' decisions

```python
decisions = pd.DataFrame([labels[claim["claim_id"]] for claim in claims])
decisions["decision"].value_counts()
```

- `[labels[claim["claim_id"]] for claim in claims]` gets the handler's decision on each claim.
- `pd.DataFrame(...)` turns that list into a table.
- `decisions["decision"].value_counts()` picks one column and counts each value in it.

| Decision | Claims |
|---|---|
| approve | 12 |
| decline | 5 |
| refer | 3 |

**Remember this number: 60%.** Approving everything without reading it would get 12 of 20 right. This is the **baseline**. A model is only useful if it clearly beats it.

### Step 6: two versions of the policy wording

```python
policy_wording = (DATA / "policy_wording.md").read_text(encoding="utf-8")
short_wording = (DATA / "policy_wording_short.md").read_text(encoding="utf-8")

print(f"The policy wording is {len(policy_wording.split()):,} words")
print(f"The short version is {len(short_wording.split()):,} words")
```

- The first two lines read the full policy wording and a shorter version.
- `.split()` with nothing in the brackets splits text into words, and `len(...)` counts them.
- `:,` adds a comma to large numbers.

**Your result:** 1,369 words in the full version and 808 in the short one.

### Step 7: split the wording into sections

```python
def split_sections(wording):
    """Split the wording into its opening lines and a dict of its sections, keyed by heading."""
    parts = wording.split("\n## ")
    sections = {part.split("\n")[0].strip(): "## " + part for part in parts[1:]}
    return parts[0], sections


opening, sections = split_sections(short_wording)
list(sections)
```

In the wording file, each section starts with a heading like `## Trip Delay`. This function cuts the text at those headings.

- `wording.split("\n## ")` cuts wherever a new line starts with `## `. `\n` means "new line". The result is a list: the opening lines first, then one piece for each section.
- `parts[1:]` means "from the second item on", which skips the opening lines.
- `part.split("\n")[0].strip()` takes the first line of a piece, which is its heading. `.strip()` removes spaces at the ends.
- `"## " + part` puts back the `## ` that the split removed.
- `sections` is then a dict like `{"Trip Delay": "## Trip Delay\n\nThe carrier delays..."}`.
- `list(sections)` shows the dict's keys, which are the 11 headings.

### Step 8: choose the sections a claim needs

```python
BENEFITS = {
    "trip_cancellation": "Cancellation and Interruption",
    "trip_interruption": "Cancellation and Interruption",
    "trip_delay": "Trip Delay",
    "baggage_delay": "Baggage Delay",
    "baggage": "Baggage",
    "passport": "Passport",
    "emergency_medical": "Emergency Medical",
}


def make_wording(claim):
    """The sections of the short wording that this claim needs: the limits, its benefit, the add-ons if the policy has any, and the rules for every claim."""
    headings = ["Limits", BENEFITS[claim["claim_type"]]]
    if policies[claim["policy_id"]]["add_ons"]:
        headings.append("Add-ons")
    headings += ["Never covered", "Payment", "Claims"]
    return "\n\n".join([opening.strip()] + [sections[heading].strip() for heading in headings])
```

`BENEFITS` is a lookup table from a claim's type to the heading that covers it.

**`make_wording`** puts together the wording for one claim.

- `headings = ["Limits", ...]` starts with the limits table and the section for this type of claim.
- `if policies[...]["add_ons"]:` checks whether the customer's policy has add-ons. An empty list counts as false.
- `headings.append("Add-ons")` adds one heading to the list, and `headings += [...]` adds the three that every claim needs.
- `sections[heading].strip()` looks up the text of each section.
- `"\n\n".join(...)` glues the opening lines and the sections into one text, with a blank line between them.

A trip delay claim no longer carries the rules on passports, baggage or medical bills.

### Step 9: build the prompt

```python
INSTRUCTIONS = """You are a claims handler at UnderCover Travel Insurance.
Decide the claim you are given, using the policy wording below and the customer's policy record.

Choose one decision:
- approve: the wording covers the claim and the required documents are attached. Work out the payout using the Payment section.
- decline: the wording does not cover the claim.
- refer: a colleague needs to look at it, because a required document is missing, or the story and the documents disagree, or the wording does not settle the question.
"""


def make_user_prompt(claim):
    """The policy record and the claim as compact JSON, without the ids and the text of the documents."""
    policy = policies[claim["policy_id"]]
    record = {key: value for key, value in policy.items() if key not in ["policy_id", "customer_id", "sold_through", "status"]}
    details = {key: value for key, value in claim.items() if key not in ["policy_id", "customer_id", "status"]}
    details["documents"] = [{"name": document["name"], "type": document["type"]} for document in claim["documents"]]
    return f"""# Policy record

{json.dumps(record)}

# Claim

{json.dumps(details)}
"""


def make_messages(claim):
    """Build the messages for one claim: the task and the wording it needs, then the policy record and the claim."""
    return [
        {"role": "system", "content": f"{INSTRUCTIONS}\n{make_wording(claim)}\n"},
        {"role": "user", "content": make_user_prompt(claim)},
    ]
```

**`INSTRUCTIONS`** is the task in plain English: who the model is, what to do and the three decisions it can make. Triple quotes let text run over several lines.

**`make_user_prompt`** writes out the customer's policy and claim.

- `policy = policies[claim["policy_id"]]` finds the policy record.
- `record = {... if key not in [...]}` copies the record without the fields in the list. `.items()` gives each key with its value.
- `details = {...}` does the same for the claim.
- `details["documents"] = [...]` keeps only each document's name and type. **What the documents say is left out.**
- `json.dumps(record)` turns a dict into JSON text on one line, which uses fewer tokens than indented JSON.

**`make_messages`** returns the two messages that chat models expect. The `system` message has the instructions and the policy wording. The `user` message has this customer's policy record and claim.

> **What the saving costs.** The model can see that a hotel receipt is attached, but not what it says. A smaller prompt is cheaper and faster, but check that you haven't removed something that matters. In Part 5 you'll see that it did matter here.

### Step 10: read the finished prompt

```python
messages = make_messages(claims[0])
print(messages[0]["content"])
print(messages[1]["content"])
```

This builds the prompt for the first claim and prints both messages. Always read your real prompt like this before you spend money on it. It's the quickest way to spot a missing section or a mistake.

<div style="page-break-before: always;"></div>

## Part 2: models in the cloud, on OpenRouter

### Step 11: the shape of the answer

```python
class ClaimDecision(BaseModel):
    """A claims handler's decision on one claim."""

    rationale: str = Field(description="2-3 sentences to explain the decision along with the relevant section of the policy")
    decision: Literal["approve", "decline", "refer"]
    payout: float = Field(description="The amount to pay in US dollars, or 0 for a decline or a referral")
```

This is **Structured Outputs**: the model must answer in this exact shape, so the code can read it reliably.

- `class ClaimDecision(BaseModel):` defines a new shape, built on Pydantic's `BaseModel`.
- `rationale: str` is the explanation, as text. The `description` tells the model what to write.
- `decision: Literal["approve", "decline", "refer"]` must be one of those three words.
- `payout: float` is a number that can have decimals.

**The order matters.** A model writes from start to finish, so putting `rationale` first makes it work through the claim before it decides.

### Step 12: ask a model, with `ask` and `decide`

```python
def ask(model, effort, messages, ignore=None):
    """Send the messages to a model on OpenRouter with Structured Outputs, and ask again if the reply can't be used."""
    provider = {"require_parameters": True}
    if ignore:
        provider["ignore"] = ignore
    for attempt in range(1, 4):
        try:
            return openrouter.chat.completions.parse(
                model=model,
                messages=messages,
                response_format=ClaimDecision,
                reasoning_effort=effort,
                extra_body={"provider": provider},
            )
        except (LengthFinishReasonError, ContentFilterFinishReasonError, ValidationError) as error:
            print(f"{type(error).__name__} on try {attempt}, so we ask again")
    raise RuntimeError(f"No answer from {model} after 3 tries")


def decide(claim, model, effort, ignore=None):
    """Ask one model on OpenRouter to decide one claim, skipping any providers listed in ignore."""
    start = time.time()
    response = ask(model, effort, make_messages(claim), ignore)
    answer = response.choices[0].message.parsed
    decision, payout, rationale = answer.decision, answer.payout, answer.rationale
    return {
        "model": model,
        "effort": effort,
        "where": "OpenRouter",
        "claim_id": claim["claim_id"],
        "decision": decision,
        "payout": payout,
        "rationale": rationale,
        "provider": response.provider,
        "input_tokens": response.usage.prompt_tokens,
        "cost": response.usage.cost,
        "seconds": round(time.time() - start, 1),
    }
```

**`ask`** sends the messages, and tries again if the reply can't be used.

- `ignore=None` is an optional list of providers to skip.
- `provider = {"require_parameters": True}` tells OpenRouter to use only providers that support everything we send, including Structured Outputs.
- `if ignore:` adds the providers to skip, when there are any.
- `for attempt in range(1, 4):` counts 1, 2, 3. The end number isn't included.
- `try:` means "run this, and be ready for something to go wrong".
- `return openrouter.chat.completions.parse(...)` calls the model. If it works, `return` leaves the function straight away.
  - `model` is the OpenRouter id, such as `z-ai/glm-5.3-flash`.
  - `messages` is the prompt.
  - `response_format=ClaimDecision` asks for our shape.
  - `reasoning_effort` is how much the model thinks first.
  - `extra_body` carries settings that only OpenRouter understands.
- `except (...) as error:` runs only if one of these happened:
  - `LengthFinishReasonError`: the reply was cut off because it got too long.
  - `ContentFilterFinishReasonError`: the provider's content filter blocked it.
  - `ValidationError`: the reply didn't fit our shape.
- `type(error).__name__` is the name of the error, for the message. The loop then moves to the next try.
- `raise RuntimeError(...)` is reached only after three failures. It stops with a clear message.

`max_retries=5` in step 2 and this loop do different jobs. The first handles calls that fail. This one handles calls that work but return an unusable answer.

**`decide`** gets one decision and packs up everything we want to know about it.

- `start = time.time()` notes the time.
- `response = ask(...)` builds the prompt and calls the model.
- `response.choices[0].message.parsed` is the answer, as a `ClaimDecision`.
- `decision, payout, rationale = ...` puts its three fields into three variables.
- `return {...}` gives back a dict. It holds what was run, the answer, and:
  - `response.provider`: the company that served the model
  - `response.usage.prompt_tokens`: the number of input tokens
  - `response.usage.cost`: the cost in dollars, as reported by OpenRouter
  - `round(time.time() - start, 1)`: the seconds taken, to one decimal place

### Step 13: try it on one claim

```python
first = decide(claims[0], "deepseek/deepseek-v4.1-flash", "low")
first
```

The first line runs one claim and keeps the result in `first`. The second line displays it.

**Your result:** approve, $420.00, the same as the handler. It took 3.2 seconds, cost $0.0005 and was served by CoreWeave.

### Step 14: what the smaller prompt saves

```python
def make_day2_messages(claim):
    """Day 2's prompt: the whole policy wording, and the policy record and the claim as indented JSON."""
    policy = policies[claim["policy_id"]]
    return [
        {"role": "system", "content": f"{INSTRUCTIONS}\n{policy_wording}\n"},
        {"role": "user", "content": f"# Policy record\n\n{json.dumps(policy, indent=2)}\n\n# Claim\n\n{json.dumps(claim, indent=2)}\n"},
    ]


day2 = openrouter.chat.completions.parse(
    model="deepseek/deepseek-v4.1-flash",
    messages=make_day2_messages(claims[0]),
    response_format=ClaimDecision,
    reasoning_effort="low",
    extra_body={"provider": {"require_parameters": True}},
)

print(f"Day 2's prompt: {day2.usage.prompt_tokens:,} input tokens")
print(f"Today's prompt: {first['input_tokens']:,} input tokens")
```

- `make_day2_messages` rebuilds the old prompt, with the whole policy wording and every field of the policy and the claim.
- `json.dumps(policy, indent=2)` spreads the JSON over many lines. That's easier for people to read, but uses more tokens.
- `day2 = ...` sends it to the same model with the same settings, so only the prompt is different.
- The two `print` lines compare the input tokens. `first` comes from step 13, so run that step first.

**Your result:** 2,865 tokens before and 1,254 now, less than half. You pay for input tokens on every claim, so the saving repeats every time.

### Step 15: score the answers

```python
def is_right(answer, label):
    """True when the decision matches the handler's and the payout is within a dollar."""
    return answer["decision"] == label["decision"] and abs(answer["payout"] - label["payout"]) <= 1


def score(answer, label):
    """Add the difficulty, and whether the decision, and the decision with the payout, match the handler's."""
    return {
        **answer,
        "difficulty": label["difficulty"],
        "decision_right": answer["decision"] == label["decision"],
        "right": is_right(answer, label),
    }


def report(results):
    """Print how a run did: the decisions right, the decisions right with the payout too, the cost and the time."""
    decisions_right = sum(result["decision_right"] for result in results)
    right = sum(result["right"] for result in results)
    cost = sum(result["cost"] for result in results)
    seconds = sum(result["seconds"] for result in results)
    print(f"{results[0]['model']}: {decisions_right} of {len(results)} decisions right, {right} with the payout too, ${cost:.4f} in {seconds:.0f} seconds")
```

**`is_right`** is the strict test. Both parts must be true, because of the `and`:

- `answer["decision"] == label["decision"]`: the decision matches the handler's.
- `abs(answer["payout"] - label["payout"]) <= 1`: the payout is within $1. `abs` removes any minus sign, so too high and too low count the same.

**`score`** adds the marks to an answer.

- `**answer` copies everything from the `answer` dict into the new one.
- `"difficulty"` comes from the handler's label.
- `"decision_right"` is true when the decision alone matches.
- `"right"` is true when the decision and the payout both match.

**`report`** prints one line of totals.

- `sum(result["decision_right"] for result in results)` counts the right decisions. Python treats `True` as 1 and `False` as 0, so adding them up counts them.
- The next three lines add up `right`, `cost` and `seconds`.
- `${cost:.4f}` shows 4 decimal places, and `{seconds:.0f}` shows none.

To see the time in minutes too, add `({seconds / 60:.1f} minutes)` after `seconds` at the end of the `print` line.

### Step 16: run all the claims, with `run`

```python
def run(model, effort, claims, labels, ignore=None):
    """Run a model on OpenRouter on the claims and compare against the labels."""
    results = []
    # TQDM is a progress bar
    for claim in tqdm(claims, desc=model):
        answer = decide(claim, model, effort, ignore)
        results.append(score(answer, labels[claim["claim_id"]]))
    report(results)
    return results
```

- `results = []` starts an empty list.
- `for claim in tqdm(claims, desc=model):` takes the claims one at a time, with a progress bar.
- `answer = decide(...)` gets the model's decision.
- `labels[claim["claim_id"]]` finds the handler's decision on the same claim.
- `results.append(score(...))` scores the answer and adds it to the list.
- `report(results)` prints the totals, and `return results` hands back all 20 results for Part 4.

Steps 15 and 16 only define functions, so they finish instantly and show nothing.

### Step 17: run the first seven models

Each line is its own cell in the notebook. You pass `run` the model's id, the reasoning effort, the claims and the labels.

```python
mimo = run("xiaomi/mimo-v2.6-pro", None, claims, labels)
glm = run("z-ai/glm-5.3-flash", "low", claims, labels, ignore=["wafer"])
kimi = run("moonshotai/kimi-k3", "low", claims, labels)
kimi_Flash = run("moonshotai/kimi-k3.2-flash", "low", claims, labels)
deepseek = run("deepseek/deepseek-v4.1-flash", "low", claims, labels)
nemotron = run("nvidia/nemotron-3-ultra-550b-a55b", "high", claims, labels)
mistral = run("mistralai/mistral-medium-3-5", "none", claims, labels)
```

| Model | Effort | Worth knowing |
|---|---|---|
| MiMo V2.6 Pro | `None` | It has no reasoning setting |
| GLM 5.3 Flash | `"low"` | `ignore=["wafer"]` skips a provider that ignored the low setting when the course author tested it |
| Kimi K3 | `"low"` | |
| Kimi K3.2 Flash | `"low"` | You added this one. It's a smaller relative of Kimi K3 |
| DeepSeek V4.1 Flash | `"low"` | |
| Nemotron 3 Ultra | `"high"` | You raised this from the lab's `"medium"`, so keep that in mind when you compare its time and cost |
| Mistral Medium 3.5 | `"none"` | It offers only high or none |

**`"none"` and `None` are different.** `"none"`, in quotes, is a setting that turns reasoning off. `None`, without quotes, means we don't choose a setting.

### Step 18: find a model's id, with `find_models`

```python
# Nice code to lookup which models are available from a brand.
def find_models(text):
    """List OpenRouter models whose id contains the text, with what run() needs to know."""
    for model in openrouter.models.list():
        if text.lower() in model.id:
            info = model.model_dump()
            efforts = (info.get("reasoning") or {}).get("supported_efforts")
            structured = "structured_outputs" in info["supported_parameters"]
            print(f"{model.id} | efforts: {efforts} | structured outputs: {structured}")

find_models("nemotron")
```

This looks up what you need to know before you test a new model. It's free, because it only reads OpenRouter's list.

- `for model in openrouter.models.list():` goes through every model on OpenRouter.
- `if text.lower() in model.id:` keeps those whose id contains your text. `.lower()` makes your text lower case, like the ids.
- `info = model.model_dump()` turns the model's details into a dict.
- `(info.get("reasoning") or {}).get("supported_efforts")` reads the effort levels safely. `.get` gives `None` when something is missing, and `or {}` swaps that for an empty dict so the second `.get` still works.
- `"structured_outputs" in info["supported_parameters"]` is true when the model supports Structured Outputs, which this lab needs.

| It shows | What to do |
|---|---|
| `efforts: ['high', 'medium', 'none']` | Pass one of these, in quotes |
| `efforts: None` | Pass `None`, without quotes |
| `structured outputs: False` | Skip this model |

### Step 19: test two more models

Again, each block is its own cell. Try one claim first to see the cost, then run all 20.

```python
# Before running all 20 claims, try one. It shows the cost of that claim, 
# so multiply by 20 for a rough total. 
decide(claims[0], "minimax/minimax-m4", "low")
```

```python
minimax = run("minimax/minimax-m4", "low", claims, labels)
```

```python
decide(claims[0], "tencent/hy4.1-flash", "none")
```

```python
tencent = run("tencent/hy4.1-flash", "none", claims, labels)
```

**The saved result for Hy4.1 Flash on one claim doesn't match its code.** The code says `"none"`, but the result says `'effort': 'high'`. You probably ran it with `"high"` and changed the code afterwards. A notebook keeps the old result until you run the cell again.

It does show what reasoning costs. At `high`, one claim took 55.5 seconds and cost $0.00093. At `none`, the 20 claims averaged 2.7 seconds and $0.00012 each.

<div style="page-break-before: always;"></div>

## Part 3: models on your own computer

**Ollama** is an app that runs open-weight models on your computer. You use it from the terminal like this:

| Command | What it does |
|---|---|
| `ollama list` | Shows the models you have |
| `ollama pull <model_name>` | Downloads a model |
| `ollama rm <model_name>` | Deletes a model, to free up disk space |

In a name like `qwen3.5:4b`, `4b` means 4 billion parameters. More parameters usually means better answers, but the model needs more memory and runs slower.

### Step 20: download the models

```python
# DO NOT RUN This downloads the models from ollama.
# Check the models in ollama using 'ollama list' in terminal
# remove models 'ollama rm <model_name>'
# add new models 'ollama pull <model_name>'


print(ollama.pull("qwen3.5:4b").status)
print(ollama.pull("gemma4:e2b-it-qat").status)
```

```python
# Optional: a 9.6 GB download, and the slowest of the three
print(ollama.pull("gemma4:e4b").status)
```

- `ollama.pull("...")` downloads a model, the same as `ollama pull` in the terminal. It doesn't run the model.
- `.status` is the outcome, and `success` means it's ready.

Your "DO NOT RUN" note is a good reminder, because these downloads are several GB each. If you already have a model, pulling it again only downloads something when there's a newer version.

### Step 21: decide one claim locally, with `decide_locally`

```python
def decide_locally(claim, model):
    """Ask a model on this computer to decide one claim, through Ollama."""
    start = time.time()
    response = ollama.chat(
        model=model,
        messages=make_messages(claim),
        format=ClaimDecision.model_json_schema(),
        think=False,
        options={"num_ctx": 8192},
    )
    answer = ClaimDecision.model_validate_json(response.message.content)
    return {
        "model": model,
        "effort": "none",
        "where": "This computer",
        "claim_id": claim["claim_id"],
        "decision": answer.decision,
        "payout": answer.payout,
        "rationale": answer.rationale,
        "input_tokens": response.prompt_eval_count,
        "cost": 0.0,
        "seconds": round(time.time() - start, 1),
    }
```

This is `decide` again, with Ollama in place of OpenRouter. These lines are different:

- `ollama.chat(...)` calls the model on your computer. No API key is needed.
- `messages=make_messages(claim)` is the same prompt as before, so the comparison is fair.
- `format=ClaimDecision.model_json_schema()` describes our shape in a standard format called JSON Schema. Ollama holds the model to it.
- `think=False` turns reasoning off, to keep small models quick.
- `options={"num_ctx": 8192}` sets the **context window**: how many tokens the model can handle at once, counting the prompt and the reply.
- `ClaimDecision.model_validate_json(...)` turns the JSON text into a `ClaimDecision` and checks that it fits.
- `response.prompt_eval_count` is Ollama's name for the number of input tokens.
- `"cost": 0.0`, because there's nothing to pay for each call.

The dict has the same keys as the one from `decide`, apart from `provider`. That's why `score`, `report` and the table in Part 4 work without changes.

### Step 22: run all the claims locally, with `run_locally`

```python
def run_locally(model, claims, labels):
    """Run a model on this computer on the claims and compare against the labels."""
    results = []
    for claim in tqdm(claims, desc=model):
        answer = decide_locally(claim, model)
        results.append(score(answer, labels[claim["claim_id"]]))
    ollama.generate(model=model, keep_alive=0)  # unload the model, so the next one has the memory
    report(results)
    return results
```

It's the same as `run`, with one extra line. `ollama.generate(model=model, keep_alive=0)` unloads the model from memory, to leave room for the next one.

### Step 23: try three models on one claim

```python
# Piece of code to assess claims and estimate the time it takes per claim.

first_local = decide_locally(claims[0], "qwen3.5:4b")
first_local
```

```python
first_local = decide_locally(claims[0], "gemma4:e4b")
first_local
```

```python
first_local = decide_locally(claims[0], "qwen2.5:3b")
first_local
```

Each cell runs the first claim on one model. All three reuse the name `first_local`, so each one replaces the last. The handler approved this claim and paid **$420**:

| Model | Decision | Payout | Seconds |
|---|---|---|---|
| `qwen3.5:4b` | approve | $475 | 16.7 |
| `gemma4:e4b` | approve | $420 | 46.9 |
| `qwen2.5:3b` | approve | $420 | 8.9 |

Read the rationales too, because they show things the score doesn't:

- **`qwen3.5:4b` made the right decision with the wrong payout.** The hotel cost $245, but it used the $300 per-item limit instead of the lower amount.
- **`qwen2.5:3b` got the right answer with a mistake in its reasoning.** It says the waiting period is 3 hours, but that's for the First plan. This customer has Premium, which is 6. The delay was long enough for either.

### Step 24: run all 20 claims locally

```python
qwen2 = run_locally("qwen2.5:3b", claims, labels)
```

```python
qwen3 = run_locally("qwen3.5:4b", claims, labels)
```

```python
# Optional: only if you pulled gemma4:e4b
# IMPOSSIBLE to run... 

gemma_e4b = run_locally("gemma4:e4b", claims, labels)
```

- `qwen2.5:3b` took 90 seconds. `qwen3.5:4b` took 558, just over 9 minutes.
- `gemma4:e4b` ended in a `KeyboardInterrupt`, which means it was stopped by hand. At about 47 seconds a claim, all 20 would take around 16 minutes. So it's very slow on your computer rather than impossible.
- Because that run never finished, the variable `gemma_e4b` doesn't exist. It has to stay out of the list in step 28.

<div style="page-break-before: always;"></div>

## Optional: Cerebras

OpenRouter passes your request on to a provider. You can also go straight to one. Cerebras makes its own chips and is known for speed. You didn't run this part, but here's how it works.

### Step 25: connect to Cerebras

```python
cerebras_api_key = os.getenv("CEREBRAS_API_KEY")
CEREBRAS_BASE_URL = "https://api.cerebras.ai/v1"

if cerebras_api_key:
    print("Cerebras API key found")
    cerebras = OpenAI(base_url=CEREBRAS_BASE_URL, api_key=cerebras_api_key, timeout=120, max_retries=5)
else:
    print("No Cerebras API key found. Add CEREBRAS_API_KEY to the .env file")
```

It's the same pattern as step 2, with a different key and address. The client is created inside the `if`, so without a key there's no `cerebras` client and the next steps would fail.

### Step 26: decide claims on Cerebras

```python
CEREBRAS_INPUT_PRICE = 0.99 / 1_000_000
CEREBRAS_OUTPUT_PRICE = 1.49 / 1_000_000


def decide_on_cerebras(claim, model, effort):
    """Ask a model on Cerebras to decide one claim."""
    start = time.time()
    response = cerebras.chat.completions.parse(
        model=model,
        messages=make_messages(claim),
        response_format=ClaimDecision,
        reasoning_effort=effort,
    )
    answer = response.choices[0].message.parsed
    usage = response.usage
    return {
        "model": model,
        "effort": effort,
        "where": "Cerebras",
        "claim_id": claim["claim_id"],
        "decision": answer.decision,
        "payout": answer.payout,
        "rationale": answer.rationale,
        "input_tokens": usage.prompt_tokens,
        "cost": usage.prompt_tokens * CEREBRAS_INPUT_PRICE + usage.completion_tokens * CEREBRAS_OUTPUT_PRICE,
        "seconds": round(time.time() - start, 1),
    }


def run_on_cerebras(model, effort, claims, labels):
    """Run a model on Cerebras on the claims and compare against the labels."""
    results = []
    for claim in tqdm(claims, desc=model):
        answer = decide_on_cerebras(claim, model, effort)
        results.append(score(answer, labels[claim["claim_id"]]))
    report(results)
    return results
```

- `0.99 / 1_000_000` turns "$0.99 per million tokens" into the price of one token. The underscores only make the number easier to read.
- **`decide_on_cerebras`** is `decide` with the `cerebras` client. There's no `extra_body`, because those settings were only for OpenRouter.
- `"cost": ...` is worked out by hand, because Cerebras doesn't report it: input tokens times the input price, plus output tokens times the output price.
- **`run_on_cerebras`** is `run`, calling `decide_on_cerebras`.

### Step 27: the Cerebras runs, switched off

```python
# qwen_cerebras = run_on_cerebras("qwen-3.8-27b", "none", claims, labels)
# qwen_cerebras_low = run_on_cerebras("qwen-3.8-27b", "low", claims, labels)
# qwen_cerebras_high = run_on_cerebras("qwen-3.8-27b", "high", claims, labels)
```

The `#` turns each line into a comment, so Python skips it. To use them, add a `CEREBRAS_API_KEY` to `.env`, run steps 2, 25 and 26, and remove the `#`. They run the same model at three effort levels, to show what more reasoning buys you.

<div style="page-break-before: always;"></div>

## Part 4: accuracy, cost and speed side by side

### Step 28: the comparison table

```python
# If you skipped Gemma 4 E4B or Cerebras, take gemma_e4b or the three qwen_cerebras results out of this list
experiments = [mimo, glm, kimi, kimi_Flash, deepseek, nemotron, mistral, minimax, tencent, qwen2, qwen3]

rows = []
for results in experiments:
    count = len(results)
    rows.append({
        "model": results[0]["model"].split("/")[-1],
        "where": results[0]["where"],
        "reasoning": results[0]["effort"] or "not set",
        "decision right (%)": round(100 * sum(result["decision_right"] for result in results) / count),
        "decision and payout right (%)": round(100 * sum(result["right"] for result in results) / count),
        "seconds a claim": round(sum(result["seconds"] for result in results) / count, 1),
        "cost a claim ($)": round(sum(result["cost"] for result in results) / count, 5),
    })

summary = pd.DataFrame(rows)
summary
```

- `experiments = [...]` lists the results of every run. Each name must be a run that finished, or you'll get a `NameError`.
- `for results in experiments:` takes one model's results at a time, and `count` is its number of claims.
- `rows.append({...})` adds a row. The keys become the column names:
  - `.split("/")[-1]` cuts the id at the `/` and takes the last piece, so `moonshotai/kimi-k3` becomes `kimi-k3`.
  - `results[0]["effort"] or "not set"` shows `not set` when the effort is `None`.
  - `round(100 * sum(...) / count)` turns a count into a percentage.
  - `round(sum(...) / count, 1)` is an average. The cost uses 5 decimals because the amounts are so small.
- `summary = pd.DataFrame(rows)` makes the table, and `summary` displays it.

**Your results**, from one run of each model, best first:

| Model | Effort | Decision right | Decision and payout right | Seconds a claim | Cost a claim |
|---|---|---|---|---|---|
| deepseek-v4.1-flash | low | 85% | 75% | 5.0 | $0.00094 |
| mimo-v2.6-pro | not set | 80% | 70% | 17.4 | $0.00106 |
| nemotron-3-ultra-550b-a55b | high | 80% | 70% | 16.8 | $0.00293 |
| kimi-k3 | low | 80% | 70% | 3.3 | $0.00350 |
| hy4.1-flash | none | 75% | 70% | 2.7 | $0.00012 |
| kimi-k3.2-flash | low | 85% | 65% | 1.4 | $0.00052 |
| minimax-m4 | low | 75% | 65% | 6.2 | $0.00278 |
| glm-5.3-flash | low | 75% | 55% | 1.6 | $0.00019 |
| mistral-medium-3-5 | none | 70% | 50% | 1.5 | $0.00263 |
| qwen3.5:4b (your computer) | none | 65% | 35% | 27.9 | free |
| qwen2.5:3b (your computer) | none | 60% | 25% | 4.5 | free |

What stands out:

- **DeepSeek V4.1 Flash scored highest**, with 75% right on the decision and the payout.
- **Hy4.1 Flash was the cheapest cloud model**, at about an eighth of DeepSeek's cost. Treat its 70% with care, though. In Part 5 it averages 57% with all providers, and 67% without Tencent.
- **A higher price didn't mean better answers.** Kimi K3 cost the most, and Mistral was among the most expensive with the lowest score of the cloud models.
- **Payouts are harder than decisions.** Every model scored lower once the payout had to be right too.

> **Be careful with small gaps.** With 20 claims, one claim is worth 5 points. Each of these scores comes from a single run, and Part 5 shows how much one model's score can move.

### Step 29: accuracy against cost

```python
fig = px.scatter(
    summary,
    x="cost a claim ($)",
    y="decision and payout right (%)",
    color="where",
    text="model",
    title="Accuracy against cost",
    height=600,
)
fig.update_traces(marker_size=14, textposition="top center")
fig.update_yaxes(range=[0, 100])
fig.show()
```

- `px.scatter(` draws one dot for each row of a table, and `summary` is the table.
- `x` and `y` are the columns for the two directions. The names must match the table exactly.
- `color="where"` gives OpenRouter and your computer their own colors.
- `text="model"` writes the model's name by its dot.
- `title` and `height` set the heading and the height in pixels.
- `fig.update_traces(...)` makes the dots bigger and puts the names above them.
- `fig.update_yaxes(range=[0, 100])` runs the vertical axis from 0 to 100, so small differences don't look bigger than they are.
- `fig.show()` displays the chart.

The best place to be is the **top left**: accurate and cheap.

### Step 30: accuracy against speed

```python
fig = px.scatter(
    summary,
    x="seconds a claim",
    y="decision and payout right (%)",
    color="where",
    text="model",
    title="Accuracy against speed",
    height=600,
)
fig.update_traces(marker_size=14, textposition="top center")
fig.update_yaxes(range=[0, 100])
fig.show()
```

It's the same chart with `x="seconds a claim"` and a new title. Top left is best again: accurate and fast.

### Step 31: all three at once

```python
fig = px.scatter_3d(
    summary,
    x="cost a claim ($)",
    y="seconds a claim",
    z="decision and payout right (%)",
    color="where",
    text="model",
    title="Accuracy, cost and speed",
    height=700,
)
fig.show()
```

`px.scatter_3d` draws in three directions, so there's a `z` as well. Here `z`, the height, is the accuracy. Drag the chart to turn it. It's fun to explore, but the two flat charts are easier to read and better for showing to a customer.

<div style="page-break-before: always;"></div>

## Part 5: running one model many times

A model can answer the same claim differently each time, so a score from one run could be lucky or unlucky. In this experiment, which you added, Hy4.1 Flash decides the same 20 claims again and again. It asks three questions:

1. **How much does the score move** from one run to the next?
2. **Which claims does it get right every time**, and which depend on the run?
3. **Does it matter which provider serves the model?**

In the notebook, these cells come at the end of Part 2, straight after the single run of Hy4.1 Flash. They need `claims`, `labels`, `decide` and `score`, so run the setup steps first.

### Step 32: repeat the run

```python
from concurrent.futures import ThreadPoolExecutor

RUNS = 15


def decide_with_hy(claim):
    """Ask Hy4.1 Flash to decide one claim, and score its answer."""
    return score(decide(claim, "tencent/hy4.1-flash", "none"), labels[claim["claim_id"]])


hy_answers = []
for run_number in tqdm(range(1, RUNS + 1), desc="Runs of hy4.1-flash"):
    with ThreadPoolExecutor(max_workers=5) as pool:
        answers = list(pool.map(decide_with_hy, claims))
    hy_answers += [{**answer, "run": run_number} for answer in answers]

print(f"{len(hy_answers)} answers for ${sum(answer['cost'] for answer in hy_answers):.4f}")
```

- `from concurrent.futures import ThreadPoolExecutor` brings in Python's tool for doing several things at once.
- `RUNS = 15` is the number of runs. Try 2 first if you want a quick test.
- **`decide_with_hy(claim)`** does one claim from start to finish: `decide` asks the model, and `score` compares its answer with the handler's.
- `hy_answers = []` starts an empty list for all the answers.
- `for run_number in tqdm(range(1, RUNS + 1), ...)` counts from 1 to 15. `range` stops before its last number, so we add 1.
- `with ThreadPoolExecutor(max_workers=5) as pool:` opens a team of five workers, and closes it when the run is done. Most of the time is spent waiting for replies, so five workers finish much sooner than one.
- `pool.map(decide_with_hy, claims)` gives each claim to the next free worker. The answers come back in the same order as the claims. `list(...)` waits for all of them.
- `{**answer, "run": run_number}` copies an answer and adds the number of its run. `+=` adds the run's 20 answers to the list.

A run is added only once all 20 claims are answered. If you stop the cell, you keep the runs before it. Running the cell again starts from nothing and pays for every run again.

**What happened:** the cell was stopped during run 12, so you have 11 complete runs, or 220 answers.

### Step 33: draw the grid of claims and runs

```python
RIGHT, WRONG_PAYOUT, WRONG_DECISION = "Right", "Right decision, wrong payout", "Wrong decision"


def outcome(answer):
    """Name how one answer compares with the handler's."""
    if answer["right"]:
        return RIGHT
    return WRONG_PAYOUT if answer["decision_right"] else WRONG_DECISION


hy = pd.DataFrame(hy_answers)
hy["outcome"] = [outcome(answer) for answer in hy_answers]
hy["handler decision"] = [labels[claim_id]["decision"] for claim_id in hy["claim_id"]]
hy["handler payout"] = [labels[claim_id]["payout"] for claim_id in hy["claim_id"]]

times_right = hy.groupby("claim_id")["right"].transform("sum")
hy["claim"] = hy["claim_id"] + " (" + hy["handler decision"] + ")  " + times_right.astype(str) + "/" + str(hy["run"].nunique())
hy["times right"] = times_right
claim_order = hy.sort_values(["times right", "claim_id"], ascending=[False, True])["claim"].unique()

fig = px.scatter(
    hy,
    x="run",
    y="claim",
    color="outcome",
    symbol="outcome",
    color_discrete_map={RIGHT: "#0aac23", WRONG_PAYOUT: "#fbb315", WRONG_DECISION: "#dc3c3d"},
    symbol_map={RIGHT: "square", WRONG_PAYOUT: "diamond", WRONG_DECISION: "x"},
    category_orders={"claim": claim_order, "outcome": [RIGHT, WRONG_PAYOUT, WRONG_DECISION]},
    hover_data=["decision", "payout", "handler decision", "handler payout", "provider"],
    labels={"run": "Run", "claim": "Claim (handler's decision) and times right", "outcome": ""},
    title="Hy4.1 Flash on the same claims, run after run",
    template="plotly_white",
    height=700,
)
fig.update_traces(marker_size=15)
fig.update_xaxes(dtick=1, showgrid=False)
fig.update_layout(legend={"orientation": "h", "yanchor": "bottom", "y": 1})
fig.show()
```

**Name the results**

- `RIGHT, WRONG_PAYOUT, WRONG_DECISION = ...` creates three variables in one line. The first name gets the first text, and so on.
- **`outcome(answer)`** takes one answer and gives back one of those names. If everything matches the handler's, it's `RIGHT`, and `return` ends the function there. If not, a right decision means the payout must be the problem. Otherwise the decision was wrong.

**Build the table**

- `hy = pd.DataFrame(hy_answers)` turns the list into a table with one row for each answer.
- `hy["outcome"] = [...]` adds a column by running `outcome` on every answer.
- The next two lines add the handler's decision and payout, which you see when you hover over the chart.

**Count and sort**

- `times_right = hy.groupby("claim_id")["right"].transform("sum")` counts how often each claim was right. Read it from left to right:
  - `groupby("claim_id")` groups the answers for each claim.
  - `["right"]` takes the True/False column.
  - `transform("sum")` adds them up, with True as 1, and writes the total on every row of that claim.
- `hy["claim"] = ...` joins pieces of text into a label such as `CLM-1001 (approve)  8/11`. `.astype(str)` turns numbers into text so they can be joined, and `.nunique()` counts the different runs.
- `hy["times right"] = times_right` saves the count as a column, so we can sort by it.
- `claim_order = hy.sort_values(...)` puts the claims that are right most often first, with ties in claim number order. `.unique()` keeps each label once.

**Draw the chart**

- `px.scatter(hy, x="run", y="claim", ...)` draws one mark for each answer, with the runs across and the claims down.
- `color` and `symbol` both show the result, so the chart also works in black and white.
- `color_discrete_map` and `symbol_map` choose the color and the shape for each result.
- `category_orders` puts the claims and the legend in our order.
- `hover_data` lists what you see when you hover over a mark.
- `labels`, `title`, `template` and `height` set the axis names, the heading, a white background and the height.
- `fig.update_traces(marker_size=15)` makes the marks bigger.
- `fig.update_xaxes(dtick=1, showgrid=False)` numbers every run and removes the vertical lines.
- `fig.update_layout(legend={...})` puts the legend above the chart.

**How to read it.** A green square is right, a yellow diamond is the right decision with the wrong payout, and a red cross is the wrong decision. Look along each row:

| A row that is | Tells you | What to try |
|---|---|---|
| All green squares | The model is reliable on this claim | Nothing |
| All diamonds or all crosses | It makes a mistake every time | Look at the prompt or the policy wording for this claim |
| Mixed | The result depends on the run | Clearer instructions, more reasoning, or a person to check |

### Step 34: see how much the score moves

```python
run_scores = hy.groupby("run")["right"].sum()
claim_count = hy["claim_id"].nunique()
score_counts = run_scores.value_counts().rename_axis("score").reset_index(name="runs")

print(f"Average {run_scores.mean():.1f} of {claim_count}, lowest {run_scores.min()}, highest {run_scores.max()}")

fig = px.bar(
    score_counts,
    x="score",
    y="runs",
    text="runs",
    labels={"score": f"Claims right in the run, out of {claim_count}", "runs": "Number of runs"},
    title="Hy4.1 Flash: how often each score came up",
    template="plotly_white",
    height=400,
)
fig.update_traces(width=0.6, textposition="outside", cliponaxis=False)
fig.update_xaxes(dtick=1, range=[run_scores.min() - 1.5, run_scores.max() + 1.5])
fig.update_yaxes(dtick=1, rangemode="tozero")
fig.show()
```

**Count the scores**

- `run_scores = hy.groupby("run")["right"].sum()` groups the answers by run and counts the right ones. `.sum()` gives one number for each run, where `.transform("sum")` in step 33 wrote a number on every row.
- `claim_count` is the number of different claims, 20 here.
- `score_counts = ...` makes the table for the chart. `.value_counts()` counts how many runs got each score, `.rename_axis("score")` names the scores, and `.reset_index(name="runs")` makes it an ordinary table.
- `print(...)` shows the average, the lowest and the highest score.

**Draw the chart**

- `px.bar(score_counts, x="score", y="runs", ...)` draws one bar for each score. The taller the bar, the more runs got that score.
- `text="runs"` writes the number of runs on each bar.
- `fig.update_traces(...)` leaves gaps between the bars, puts each number above its bar and stops the top one from being cut off.
- `fig.update_xaxes(...)` labels every score and leaves space at both sides.
- `fig.update_yaxes(...)` starts the bars at zero, so their heights compare fairly.

**How to read it.** Bars close together mean one run gives a fair picture of the model. Bars spread wide mean a single run tells you little.

### What the 11 runs showed

| | Decision and payout right, out of 20 |
|---|---|
| The single run in Part 2 | 14 |
| Average of the 11 runs | 11.4 |
| Lowest and highest | 9 and 13 |

On the decision alone, the 11 runs averaged 14.1.

**1. The single run was flattering.** It beat all 11 of these runs. They averaged 57%, against 70% in Part 4. The other models' scores also come from single runs, so they could move too.

**2. The claims fall into three groups.** This table has the same information as the rows of the grid:

| Claim | Handler | Right, of 11 | When it was wrong |
|---|---|---|---|
| CLM-1003 | approve | 11 | |
| CLM-1005 | approve | 11 | |
| CLM-1006 | approve | 11 | |
| CLM-1013 | decline | 11 | |
| CLM-1015 | decline | 11 | |
| CLM-1008 | approve | 10 | Wrong payout |
| CLM-1009 | approve | 9 | Wrong payout once, declined once |
| CLM-1017 | refer | 9 | Referred it, but gave a payout too |
| CLM-1001 | approve | 8 | Referred it |
| CLM-1007 | approve | 8 | Paid $150, not $50 |
| CLM-1021 | approve | 7 | Wrong payout twice, referred twice |
| CLM-1012 | decline | 6 | Referred 4 times, approved once |
| CLM-1004 | approve | 5 | Paid $136, not $186 |
| CLM-1014 | approve | 4 | Wrong payout, most often $540, not $605 |
| CLM-1002 | approve | 3 | Mostly referred it |
| CLM-1023 | refer | 1 | Mostly approved it |
| CLM-1010 | decline | 0 | Referred it every time |
| CLM-1011 | approve | 0 | Paid $1,500, not $1,150, or referred it |
| CLM-1016 | decline | 0 | Approved 6 times, referred 5 |
| CLM-1025 | refer | 0 | Approved it every time |

**3. Most of the claims it always gets wrong need facts we left out.** The smaller prompt gives the documents' names but not their text. More runs won't fix that.

| Claim | What decides it | Where that is |
|---|---|---|
| CLM-1010 | The customer had been drinking heavily | The clinic's notes |
| CLM-1016 | The kidney stone was known before the policy was bought | The hospital's summary |
| CLM-1023 and CLM-1025 | The airline gives no cause for the delay | The airline's certificate |

**4. CLM-1011 is a payout mistake.** $1,500 fits treating each line of the claim as one item. The handler counted the jacket and trousers as one item, and the camera and lens as one item, so the $300 limit applied to each pair.

**5. One provider looks weaker.** OpenRouter shared the calls between three companies:

| Provider | Answers | Decision and payout right |
|---|---|---|
| DeepInfra | 67 | 64% |
| Featherless | 85 | 62% |
| Tencent | 68 | 43% |

CLM-1004 is the clearest case. Tencent answered it 6 times and paid $136 every time. The others answered it 5 times and paid the correct $186 every time. The $50 gap is the size of the plan's deductible, which doesn't apply to delayed baggage.

On its own this is a hint and not proof, because each provider saw a different mix of claims. The next two steps test it.

### Step 35: run it again without Tencent

```python
# Without Tencent - The tencent/ in the model's name is the company that made it, and ignore=["tencent"] skips the company as a provider. You still get the same model, run by someone else.


def decide_without_tencent(claim):
    """Ask Hy4.1 Flash to decide one claim, skipping Tencent as a provider, and score its answer."""
    return score(decide(claim, "tencent/hy4.1-flash", "none", ignore=["tencent"]), labels[claim["claim_id"]])


other_answers = []
for run_number in tqdm(range(1, 12), desc="Runs without Tencent"):
    with ThreadPoolExecutor(max_workers=5) as pool:
        answers = list(pool.map(decide_without_tencent, claims))
    other_answers += [{**answer, "run": run_number} for answer in answers]

print(f"{len(other_answers)} answers for ${sum(answer['cost'] for answer in other_answers):.4f}")
```

In the notebook, you placed this cell straight after step 32. It's the same code with one change: `ignore=["tencent"]` tells OpenRouter not to use Tencent as a provider. The `tencent/` in the model's name is the company that made it, so you still get the same model, served by someone else.

- `range(1, 12)` gives 11 runs, to match the 11 you already have.
- `other_answers` keeps these answers apart from `hy_answers`, so you can compare the two.

### Step 36: compare before and after

```python
before = pd.DataFrame(hy_answers)
after = pd.DataFrame(other_answers)

for name, answers in [("All providers", before), ("Without Tencent", after)]:
    scores = answers.groupby("run")["right"].sum()
    print(f"{name}: average {scores.mean():.1f} of {len(claims)}, lowest {scores.min()}, highest {scores.max()}, over {len(scores)} runs")

print("Providers used without Tencent:", after["provider"].value_counts().to_dict())

comparison = pd.DataFrame({
    "all providers (%)": before.groupby("claim_id")["right"].mean() * 100,
    "without Tencent (%)": after.groupby("claim_id")["right"].mean() * 100,
}).round()
comparison["change"] = comparison["without Tencent (%)"] - comparison["all providers (%)"]
comparison.sort_values("change", ascending=False)
```

- `before` and `after` are tables of the two sets of answers.
- `for name, answers in [(...), (...)]:` runs the next two lines twice, once for each set. They count the right answers in each run, then print the average, the lowest and the highest.
- `after["provider"].value_counts().to_dict()` counts the answers from each provider. Tencent shouldn't be in the list.
- `comparison = pd.DataFrame({...})` makes a table with a row for each claim and a column for each set. The average of a True/False column is the share that's true, so `.mean() * 100` is a percentage. `.round()` removes the decimals.
- `comparison["change"] = ...` is the difference. A positive number means the claim did better without Tencent.
- `.sort_values("change", ascending=False)` puts the biggest improvements at the top.

### What the test showed

| | All providers | Without Tencent |
|---|---|---|
| Average, out of 20 | 11.4 (57%) | **13.4 (67%)** |
| Lowest and highest | 9 and 13 | 12 and 15 |
| Answers from | DeepInfra, Featherless and Tencent | DeepInfra and Featherless |

The 220 new answers cost $0.0149, about 1.5 cents.

**1. Leaving out Tencent helped.** The average rose by 2 claims, and even the lowest score, 12, was above the old average. The model, the prompt and the claims were the same. No claim did worse.

**2. These claims improved.** The other 10 didn't change.

| Claim | All providers | Without Tencent |
|---|---|---|
| CLM-1002 | 27% | 73% |
| CLM-1004 | 45% | 82% |
| CLM-1014 | 36% | 55% |
| CLM-1001 | 73% | 91% |
| CLM-1007 | 73% | 91% |
| CLM-1017 | 82% | 100% |
| CLM-1010 | 0% | 18% |
| CLM-1008 | 91% | 100% |
| CLM-1009 | 82% | 91% |
| CLM-1012 | 55% | 64% |

A small change, such as 82% to 91%, is only one more right answer in 11 and may be chance. The large ones, CLM-1002 and CLM-1004, are the ones to trust.

**3. The provider wasn't the whole problem.** CLM-1004 still went wrong twice in 11 runs, so the other providers make that mistake too, just less often.

**4. The claims with missing facts are still wrong.** CLM-1016 and CLM-1025 were never right, CLM-1023 was right once and CLM-1010 twice. A better provider can't supply what the prompt leaves out. CLM-1011, the payout mistake, was never right either.

> **The lesson for a real project.** On OpenRouter, a model's name doesn't fully decide what you get. Record which provider gave each answer, test the providers you plan to use, and then limit your calls to those.

<div style="page-break-before: always;"></div>

## What to do next

**Try these experiments.** Change one thing at a time, so you know what made the difference.

1. Put the text of the documents back in the prompt, and see if CLM-1010, 1016, 1023 and 1025 come right. Keep Tencent out, so the 13.4 is your starting point.
2. Run DeepSeek several times too, for a fair comparison with Hy4.1 Flash. Its 75% comes from a single run.

**Test another model:**

1. Run steps 1 to 16. Skip 13 and 14 if you don't want to pay for them.
2. Run `find_models("name")` from step 18 to get the id and the effort levels.
3. Try one claim: `decide(claims[0], "company/model", "low")`. Multiply the cost by 20 for a rough total.
4. Run all 20: `my_model = run("company/model", "low", claims, labels)`.
5. Add `my_model` to the `experiments` list in step 28, then run steps 28 to 31.

**Before you restart the kernel,** remember that it clears every variable, including your results. The results shown on the page stay, but the table and charts need the variables, so you'd have to run the models again.

## Words to remember

| Term | Meaning |
|---|---|
| **Baseline** | The score of a simple approach that you need to beat. Here, 60% for approving everything. |
| **Consistency** | Giving the same answer to the same question each time. A model can be consistently wrong. |
| **Context window** | The most tokens a model can handle at once, counting the prompt and the reply. |
| **Exception** | Python's word for an error that code can catch with `try` and `except`. |
| **Input and output tokens** | What you send, and what the model writes. Output usually costs more, and reasoning counts as output. |
| **Labels** | The known right answers. Here, the handlers' decisions. |
| **Latency** | How long you wait for an answer. |
| **Ollama** | An app that runs open-weight models on your own computer. |
| **Open-weight model** | A model whose files are published, so anyone with the hardware can run it. |
| **Parameters** | The numbers inside a model. `4b` means 4 billion of them. |
| **Provider** | A company that runs a model for you. On OpenRouter, one model can have several. |
| **Reasoning effort** | How much a model thinks before it answers. More is slower and costs more. |
| **Retry** | Trying again after something goes wrong. |
| **Run** | One pass over all 20 claims. |
| **Structured Outputs** | Asking a model to answer in a fixed shape. |
| **Thread** | A worker inside a program. Several threads can wait for replies at the same time. |
| **Token** | A piece of a word, about three quarters of a word in English. You pay for each token. |
| **Variance** | How much results differ when you repeat the same test. |
