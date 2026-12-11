# A walkthrough of the code in `week1day2.ipynb`

This guide goes through every code cell in the Week 1 Day 2 lab and explains what it does. It assumes very little coding experience, and it builds on the [walkthrough of the setup notebook](../setup/setup_notebook_walkthrough.md), so ideas explained there (variables, functions, lists, dicts, f-strings, `messages`, `response.choices[0].message.content`, tools and the agent loop) are only recapped briefly here.

Cell numbers count from 0, including the text cells, the same way as in the setup walkthrough.

## The big picture first

UnderCover is a travel insurer. Its claims handlers have already decided 25 claims, so we know the "right answers". The lab asks: **can an AI model decide these claims as well as the handlers, and what does it cost?**

It goes in four parts:

1. **Look at the data** (cells 10–24): load the claims, the handlers' decisions and the policies, and explore them with tables and charts.
2. **Ask some models** (cells 28–45): send each claim to a model, get back a decision in a fixed format, and score the model against the handlers.
3. **Optional extras** (cells 48–53): a bigger model, and Jev, a model that only picks an option.
4. **An agent** (cells 56–67): give the same job to an agent built with LangChain, which uses tools to look up the policy and record its decision.

The same three numbers come up again and again: **accuracy** (how many it got right), **cost** (in dollars) and **speed** (in seconds). These are what a real customer would ask about.

A few new Python ideas come up in this lab. They're explained where they first appear, but here's a quick list:

- **Comprehensions**, a one-line way to build a list or dict: `[claim for claim in claims if ...]`
- **pandas**, a library for tables of data (a "DataFrame" is a table)
- **Pydantic classes**, which describe the shape of some data
- **Type hints**, like `policy_id: str`, which say what kind of value something is
- **Decorators**, like `@tool`, which add extra behavior to a function

---

## Cell 4: importing the libraries

```python
import json
import os
import time
from pathlib import Path
from typing import Literal

import pandas as pd
import plotly.express as px
from dotenv import load_dotenv
from IPython.display import Markdown, display
from langchain.agents import create_agent
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from openai import OpenAI
from openrouter import OpenRouter
from pydantic import BaseModel, Field
import time
```

New ones since the setup notebook:

| Import | What it's for |
|---|---|
| `time` | Measuring how long things take, and pausing (`time.sleep`). |
| `Path` (from `pathlib`) | Working with file and folder paths. |
| `Literal` (from `typing`) | Saying "this value must be one of these exact words", for example `"approve"`, `"decline"` or `"refer"`. |
| `pandas as pd` | Tables of data. `as pd` gives it a short nickname, so we write `pd.DataFrame` instead of `pandas.DataFrame`. Everyone uses `pd`. |
| `plotly.express as px` | Drawing charts. |
| `create_agent`, `tool`, `ChatOpenAI` | Pieces of **LangChain**, a popular library for building agents. Used in Part 4. |
| `OpenRouter` | OpenRouter's own Python library. Used only for Jev in Part 3. |
| `BaseModel`, `Field` (from `pydantic`) | For describing the exact shape we want the model's answer in. Used from cell 28. |

`import time` appears twice (lines 3 and 17). That's harmless: the second one does nothing.

---

## Cell 6: connecting to OpenRouter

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

The same as cells 8 and 10 in the setup notebook: read the key from `.env`, check it's there, and create the `openrouter` client. The one difference is that there's no `MODEL` setting here, because this lab names a different model in each experiment.

The note in cell 5 mentions `time.sleep(3)`. That pauses the program for 3 seconds. New OpenRouter accounts are limited to 20 requests a minute for some models, so if you hit that limit, a pause after each model call slows you down enough to stay under it.

## Cell 8: a quick test with a system prompt

```python
messages = [
    {"role": "system", "content": "You are a helpful assistant who answers in the style of a pirate."},
    {"role": "user", "content": "What is the meaning of the universe?"}
]

response = openrouter.chat.completions.create(model="openai/gpt-6-luna", messages=messages)
display(Markdown(response.choices[0].message.content))
```

A test that the connection works. Two differences from the setup notebook:

- There's a **system prompt** (role `system`) as well as the user's message. It tells the model *how* to behave (like a pirate), and the user message says *what* to answer.
- The model is named: `openai/gpt-6-luna`, a paid model. On OpenRouter, model names are written `company/model`.

---

## Part 1: the data

### Cell 10: functions for loading the data

```python
DATA = Path("../data")


def load(name):
    """Read one of the JSON seed files."""
    return json.loads((DATA / name).read_text(encoding="utf-8"))
```

- `Path("../data")` points to the `data` folder. `..` means "go up one folder": the notebook is in `labs/`, so `../data` is the `data` folder next to `labs/`.
- `DATA / name` joins a folder and a file name into one path, so `DATA / "claims.json"` is `../data/claims.json`. (With `Path`, the `/` means "join", not "divide".)
- `.read_text(encoding="utf-8")` reads the whole file as text. `utf-8` is the standard way of storing text, which handles accents and symbols correctly.
- `json.loads(...)` turns the JSON text into Python lists and dicts.

So `load("claims.json")` gives you all the claims as a Python list.

```python
def get_sample_data(tiny=False, held_out=False):
    claims = load("evals/held_out_claims.json" if held_out else "claims.json")
    decisions = load("evals/held_out_decisions.json" if held_out else "evals/decisions.json")
    if tiny:
        chosen = {decision["claim_id"] for decision in decisions if decision["tiny"]}
        claims = [claim for claim in claims if claim["claim_id"] in chosen]
        decisions = [decision for decision in decisions if decision["tiny"]]
    labels = {decision["claim_id"]: decision for decision in decisions}
    return claims, labels
```

This loads the claims and the handlers' decisions on them. There's a lot packed in, so line by line:

- `"A" if held_out else "B"` is a one-line `if`: use `A` when `held_out` is true, otherwise `B`. `held_out` picks a second, separate set of 25 claims that's kept aside for testing later in the course. We don't use it today.
- `if tiny:` keeps only 5 claims, for people on free models with a daily limit. The code doesn't choose which 5: the data does. Every handler decision in `data/evals/decisions.json` has a field `"tiny": true` or `"tiny": false`, and five are `true` (CLM-1007, CLM-1015, CLM-1017, CLM-1020 and CLM-1021). They were picked by hand to be "one of each kind" (see `data/README.md`), so each decision type and each difficulty is in the small set. Only the decisions file has the `tiny` field, not the claims file, so the code finds the ids in the decisions first and then uses them to filter the claims. Three **comprehensions** do the work:
  - `{decision["claim_id"] for decision in decisions if decision["tiny"]}` reads as: "for each decision, if it's marked `tiny`, take its claim id". The curly braces make it a **set**, a collection that's quick to check things against.
  - `[claim for claim in claims if claim["claim_id"] in chosen]` keeps only the claims whose id is in that set.
  - The third line keeps only the matching decisions.
- `{decision["claim_id"]: decision for decision in decisions}` is a **dict comprehension**. It builds a dict where each key is a claim id and each value is the handler's decision on it, like `{"CLM-1001": {...}, "CLM-1002": {...}}`. That makes it easy to look up the decision for any claim: `labels["CLM-1001"]`.
- `return claims, labels` hands back two things at once.

Why "labels"? In AI and machine learning, the known right answers that you check a model against are called **labels**. The handlers' decisions are our labels.

**The tiny filter, step by step.** In cell 11, `TINY = False`, so as the notebook stands this block is skipped and you get all 25 claims. It only runs if you set `TINY = True`. Then:

1. `chosen = {...}` goes through all 25 decisions and keeps the claim id of each one marked `"tiny": true`, giving `{"CLM-1007", "CLM-1015", "CLM-1017", "CLM-1020", "CLM-1021"}`.
2. `claims = [...]` keeps only the claims whose id is in `chosen`: 25 claims become 5. This needs the detour through `chosen` because the claims file has no `tiny` field.
3. `decisions = [...]` keeps only the decisions marked `tiny`: 25 become 5.

Everything later in the notebook loops over `claims`, so it then works on 5 instead of 25. To see the result without changing anything, run `claims_tiny, labels_tiny = get_sample_data(tiny=True)` and then `print([claim["claim_id"] for claim in claims_tiny])` in a new cell.

A comprehension is just a short way to write a loop. These two do the same thing:

```python
kept = [claim for claim in claims if claim["claim_type"] == "trip_delay"]

kept = []
for claim in claims:
    if claim["claim_type"] == "trip_delay":
        kept.append(claim)
```

### Cell 11: loading everything

```python
TINY = False

claims, labels = get_sample_data(tiny=TINY)
policies = {policy["policy_id"]: policy for policy in load("policies.json")}
policy_wording = (DATA / "policy_wording.md").read_text(encoding="utf-8")

print(f"{len(claims)} claims, {len(labels)} labels, {len(policies)} policies")
print(f"The policy wording is {len(policy_wording.split()):,} words")
```

- `claims, labels = get_sample_data(...)` catches the two things the function returns, in order.
- `policies` is a dict of every customer's policy record, keyed by policy id, built the same way as `labels`.
- `policy_wording` is the insurance policy's full terms and conditions, as one long piece of text. This is the rulebook the model must follow.
- `len(...)` counts things. `policy_wording.split()` splits the text into words, so `len` of that counts the words. `:,` in the f-string adds commas to big numbers (`12345` shows as `12,345`).

You should see 25 claims, 25 labels and 50 policies.

### Cells 12 and 14: looking at one claim and its label

```python
claims[0]
```

```python
labels[claims[0]["claim_id"]]
```

When a cell ends with just a value, the notebook shows it. No `print` needed.

- `claims[0]` is the first claim. You'll see it's a dict with fields like `claim_type`, `summary`, `story` (the customer's own words), `items` (what they're claiming for), `amount_claimed` and `documents` (receipts, letters from the airline, and so on).
- `labels[claims[0]["claim_id"]]` reads from the inside out: get the first claim's id (`"CLM-1001"`), then look up the handler's decision for it. You'll see the `decision`, the `payout`, the handler's `reason`, what the claim `tests`, and its `difficulty`.

### Cell 16: putting the claims in a table

```python
rows = []
for claim in claims:
    label = labels[claim["claim_id"]]
    rows.append({
        "claim_id": claim["claim_id"],
        "summary": claim["summary"],
        "claim_type": claim["claim_type"],
        "amount_claimed": claim["amount_claimed"],
        "difficulty": label["difficulty"],
        "decision": label["decision"],
        "payout": label["payout"],
    })

data = pd.DataFrame(rows)
data
```

This builds a table with one row per claim, mixing a few fields from the claim with a few from the handler's decision.

- It starts with an empty list, `rows`, and for each claim adds a dict. Each dict is one row, and its keys become the column names.
- `pd.DataFrame(rows)` turns the list of dicts into a pandas **DataFrame**: a table, like a spreadsheet, that pandas can sort, filter, count and chart.
- `data` on the last line displays it.

### Cells 18 and 20: reading two claims in full

```python
home_alone = [claim for claim in claims if claim["claim_id"] == "CLM-1015"][0]
decision = labels["CLM-1015"]

display(Markdown(f"""**{home_alone['summary']}**

{home_alone['story']}

**Handler:** {decision['decision']} ${decision['payout']:,.2f}. {decision['reason']}
"""))
```

- The first line finds one claim by its id. The comprehension makes a list of all matching claims (just one), and `[0]` takes it out of the list.
- The f-string uses triple quotes so it can run over several lines, and fills in the summary, the story and the handler's decision. `**...**` makes text bold in Markdown.
- `{decision['payout']:,.2f}` formats a number as money: commas for thousands, and exactly 2 decimal places (`.2f`). So `1500` shows as `1,500.00`. The `$` just before it is an ordinary dollar sign.
- Inside the f-string, the dict keys use single quotes (`'summary'`) because the f-string itself uses double quotes.

Cell 20 does the same for CLM-1010. It calls `get_sample_data()` again first, with no arguments, so it always has the full 25 claims. That's because CLM-1010 isn't one of the 5 tiny ones, and if you'd set `TINY = True` it wouldn't be in `claims`.

### Cells 22 and 24: charts

```python
fig = px.histogram(data, x="claim_type", color="decision", title="Claims by type")
fig.show()
```

`px.histogram` counts rows and draws bars. Here it takes our `data` table, puts one bar per claim type along the bottom (`x`), and colors each bar by the handler's decision. `fig.show()` displays it.

Cell 24 draws the same kind of chart by difficulty. `category_orders` sets the order of the bars (routine, hard, manual) rather than alphabetical. The text in cell 23 explains the difficulties: **routine** and **hard** claims can be decided from the policy wording, but **manual** claims need information the model doesn't have yet (the claims manual or the customer's history). So expect the models to get manual claims wrong.

The notebook says you don't need to understand the chart code in detail, and that's right.

---

## Part 2: asking models

### Cell 28: the shape of the answer

```python
class ClaimDecision(BaseModel):
    """A claims handler's decision on one claim."""

    rationale: str = Field(description="2-3 sentences to explain the decision along with the relevant section of the policy")
    decision: Literal["approve", "decline", "refer"]
    payout: float = Field(description="The amount to pay in US dollars, or 0 for a decline or a referral")
```

To score the models, we need their answers in a predictable shape, not a paragraph of free text. This is done with **Structured Outputs**: we tell the model exactly what fields to fill in, and it replies with data in that shape.

The shape is described as a **class**. A class is a blueprint for a kind of object. `class ClaimDecision(BaseModel):` says "a ClaimDecision is a Pydantic model". Pydantic is a library for describing data, and the OpenAI library can turn a Pydantic class into a schema the model understands.

Each line inside describes one field: its name, a colon, then its type.

- `rationale: str` is text (`str` means string, i.e. text). `Field(description=...)` adds an explanation, which the model reads.
- `decision: Literal["approve", "decline", "refer"]` must be exactly one of those three words. Nothing else is allowed.
- `payout: float` is a number that can have decimals (a "float"), such as `420.0`.

Why does `rationale` come first? A model writes its answer one word at a time, in order. Putting the rationale first makes it explain its thinking before it commits to a decision, which tends to give better decisions.

### Cell 30: the prompt

```python
INSTRUCTIONS = """You are a claims handler at UnderCover Travel Insurance.
...
"""

SYSTEM_PROMPT = f"""{INSTRUCTIONS}
{policy_wording}
"""
```

- `INSTRUCTIONS` tells the model its job and what each decision means.
- `SYSTEM_PROMPT` joins the instructions and the whole policy wording into one long system prompt. It's the same for every claim.

```python
def make_user_prompt(claim):
    """The customer's policy record and the claim, as JSON."""
    policy = policies[claim["policy_id"]]
    return f"""# Policy record

{json.dumps(policy, indent=2)}

# Claim

{json.dumps(claim, indent=2)}
"""
```

The user prompt is different for each claim. It finds the customer's policy record by the claim's `policy_id`, then puts the policy and the claim in the prompt, under Markdown headings. `json.dumps(..., indent=2)` turns a Python dict back into JSON text, neatly indented. (`dumps` is the opposite of `loads`: "dump to string" versus "load from string".)

```python
def make_messages(claim):
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": make_user_prompt(claim)},
    ]
```

This puts the two together into the `messages` list for one claim. Splitting the work into small functions like this makes each piece easy to read, test and change.

### Cell 32: deciding one claim, `decide`

```python
def decide(claim, model, effort):
    """Ask one model to decide one claim."""
    start = time.time()
    response = openrouter.chat.completions.parse(
        model=model,
        messages=make_messages(claim),
        response_format=ClaimDecision,
        reasoning_effort=effort,
        extra_body={"provider": {"require_parameters": True}},
    )
    answer = response.choices[0].message.parsed
    return {
        "model": model,
        "effort": effort,
        "technique": "LLM",
        "claim_id": claim["claim_id"],
        "decision": answer.decision,
        "payout": answer.payout,
        "rationale": answer.rationale,
        "cost": response.usage.cost,
        "seconds": round(time.time() - start, 1),
    }
```

This is the core of Part 2.

- `start = time.time()` notes the current time, so we can work out later how long the call took.
- `.parse(...)` instead of `.create(...)`: this is the Structured Outputs version of the call. Its options:
  - `response_format=ClaimDecision` asks for an answer in the shape of our class.
  - `reasoning_effort=effort` sets how much the model "thinks" before answering: `"low"`, `"medium"` or `"high"`. More effort usually means better answers, but slower and more expensive ones.
  - `extra_body={"provider": {"require_parameters": True}}` is an OpenRouter setting. OpenRouter can send a request to several companies that host the same model. This says "only use a host that supports every option I've asked for", so we never silently lose Structured Outputs or the reasoning setting.
- `response.choices[0].message.parsed` is the answer, already turned into a `ClaimDecision` object. Instead of `.content` (text), we use `.parsed` (an object), and we can read its fields with a dot: `answer.decision`, `answer.payout`, `answer.rationale`.
- The function returns a dict with everything we want to keep: which model, which effort, the answer, and:
  - `response.usage.cost`: what this call cost in dollars. OpenRouter adds this to the reply.
  - `round(time.time() - start, 1)`: the seconds since `start`, rounded to 1 decimal place.
  - `"technique": "LLM"` labels this as a single model call, to tell it apart from the agent in Part 4.

### Cell 33: trying it on one claim

```python
first = decide(claims[0], "openai/gpt-6-luna", "low")
first
```

Runs `decide` on the first claim, with Luna at low effort, and shows the result. Always try one before running the whole queue.

### Cell 35: scoring, `is_right` and `run`

```python
def is_right(answer, label):
    """True when the decision matches the handler's and the payout is within a dollar."""
    return answer["decision"] == label["decision"] and abs(answer["payout"] - label["payout"]) <= 1
```

This decides whether the model was right. Both must be true:

- the decision matches the handler's (`==` means "is equal to"), **and**
- the payout is within $1 of the handler's. `abs(...)` gives the size of a difference, ignoring whether it's positive or negative, so $419.50 and $420.50 both count as right when the handler said $420.

It returns `True` or `False`.

```python
def run(model, effort, claims, labels):
    """Run the model on the claims and compare against the labels."""
    results = []
    for claim in claims:
        answer = decide(claim, model, effort)
        label = labels[claim["claim_id"]]
        results.append({**answer, "difficulty": label["difficulty"], "right": is_right(answer, label)})
    right = sum(result["right"] for result in results)
    cost = sum(result["cost"] for result in results)
    seconds = sum(result["seconds"] for result in results)
    print(f"{model} at {effort}: {right} of {len(results)} right for ${cost:.4f} in {seconds:.0f} seconds")
    return results
```

This runs one model on every claim and scores it.

- For each claim: decide it, look up the handler's label, and add a result to the list.
- `{**answer, "difficulty": ..., "right": ...}` builds a new dict: everything in `answer` (the `**` copies all its keys in), plus two more keys. So each result has the model's answer, the claim's difficulty, and whether it was right.
- `sum(result["right"] for result in results)` counts the right answers. This works because Python treats `True` as 1 and `False` as 0 when adding.
- The other two `sum` lines add up the total cost and total time.
- `:.4f` shows 4 decimal places (costs are often fractions of a cent), and `:.0f` shows no decimals.
- It prints a one-line summary, and returns the full results so we can look at them later.

### Cells 36–39: running the experiments

```python
luna_low = run("openai/gpt-6-luna", "low", claims, labels)
luna_medium = run("openai/gpt-6-luna", "medium", claims, labels)
gemini = run("google/gemini-3.5-flash-lite", "low", claims, labels)
```

Three experiments: Luna at low effort, Luna at medium effort, and a Gemini model from Google. Each runs all 25 claims and stores its results in a variable. Cell 38 is an empty spot for you to try your own: copy one of these lines and change the model name or effort.

These cells take a while, because each one makes 25 model calls, one after another.

### Cell 41: results by difficulty

```python
scored = pd.DataFrame(luna_low + luna_medium + gemini)
scored.pivot_table(index=["model", "effort"], columns="difficulty", values="right", aggfunc="sum", sort=False)
```

- `luna_low + luna_medium + gemini` joins the three lists into one list of 75 results. (`+` on lists joins them.) Then it becomes a table, `scored`.
- `pivot_table` summarizes the table, like a pivot table in Excel:
  - `index=["model", "effort"]`: one row for each model and effort
  - `columns="difficulty"`: one column for each difficulty
  - `values="right", aggfunc="sum"`: in each box, add up the `right` column, i.e. count the right answers
  - `sort=False`: keep the rows in the order they appear, rather than alphabetical

So you can see at a glance how each model did on routine, hard and manual claims.

### Cell 43: where a model got it wrong, `show_misses`

```python
def show_misses(results, labels):
    for result in results:
        if not result["right"]:
            label = labels[result["claim_id"]]
            display(Markdown(f"""**{result['claim_id']}, {label['difficulty']}**: ..."""))


show_misses(luna_low, labels)
```

For each result where the model was wrong (`if not result["right"]`), it shows what the model decided, what the handler decided, the model's rationale, the handler's reason, and what the claim was designed to test. Reading the misses is the most useful part: it shows you *why* a model gets things wrong, which tells you what to fix. To see another model's misses, pass in its results, for example `show_misses(gemini, labels)`.

### Cell 45: what it cost

```python
scored.groupby(["model", "effort"], sort=False)[["right", "cost", "seconds"]].sum()
```

Another summary, read left to right:

- `groupby(["model", "effort"])`: put the rows into groups, one for each model and effort
- `[["right", "cost", "seconds"]]`: keep just these three columns
- `.sum()`: add each column up within each group

The result is one row per experiment, with its correct answers, total cost and total time. Cell 46 explains why this matters to a business: compare the cost per claim with what a handler's time costs, and remember that different mistakes cost different amounts. A wrong approval pays out money; a wrong decline lets a customer down.

---

## Part 3: optional extras

### Cell 48: a bigger model

```python
sol = run("openai/gpt-6-sol", "high", claims, labels)
```

The same `run` function, with Luna's bigger sibling at high effort. Expect better accuracy at a higher cost and slower speed. This is the beauty of writing `run` as a function: a new experiment is one line.

### Cell 50: Jev

Jev is a different kind of model. It doesn't write text. You give it the facts and a multiple-choice question, and it returns which option it picks and how confident it is. It's very fast, but it can't explain itself or work out a payout.

```python
JEV = "typesafe/jev-1.13"
JEV_QUESTION = {
    "type": "choice",
    "instructions": "...",
    "criteria": {
        "approve": "...",
        "decline": "...",
        "refer": "...",
    },
}

openrouter_decisions = OpenRouter(api_key=openrouter_api_key, timeout_ms=60_000)
```

- `JEV_QUESTION` describes the question: a choice between three options, with what each one means.
- Jev is reached through a different part of OpenRouter that the OpenAI library doesn't know about, so this creates a second client using OpenRouter's own library. It uses the same key. `timeout_ms=60_000` is 60,000 milliseconds, which is 60 seconds. (The `_` in `60_000` is just to make big numbers easier to read; Python ignores it.)

```python
def decide_with_jev(claim):
    state = {"policy_wording": policy_wording, "policy": policies[claim["policy_id"]], "claim": claim}
    start = time.time()
    response = openrouter_decisions.alpha.decisions.create(model=JEV, state=state, questions={"decision": JEV_QUESTION})
    answer = response.answers["decision"]
    return {
        "claim_id": claim["claim_id"],
        "decision": answer.choice,
        "confidence": answer.confidence,
        "right": answer.choice == labels[claim["claim_id"]]["decision"],
        "cost": response.usage.cost,
        "seconds": round(time.time() - start, 2),
    }
```

This is like `decide`, but for Jev:

- `state` holds the facts: the policy wording, the customer's policy and the claim.
- The call sends the facts and the question. We name the question `"decision"`, and read the answer back under the same name: `response.answers["decision"]`.
- `answer.choice` is the option it picked, and `answer.confidence` is a number from 0 to 1 saying how sure it is.
- Here, "right" only checks the decision, since Jev gives no payout.

### Cell 51: comparing Jev with Luna

```python
jev = pd.DataFrame([decide_with_jev(claim) for claim in claims])
luna_decisions_right = sum(result["decision"] == labels[result["claim_id"]]["decision"] for result in luna_low)
```

- The first line runs Jev on every claim (with a comprehension) and makes a table of the results.
- The second counts how many of Luna's *decisions* were right, ignoring the payout. That makes it a fair comparison with Jev, which is only scored on the decision.
- `jev['right'].sum()` adds up a column of the table, the pandas way.

### Cell 53: trusting Jev when it's confident

```python
jev["confident"] = jev["confidence"] >= 0.9
jev.groupby("confident")["right"].agg(["sum", "count"])
```

- The first line adds a new column, `confident`: `True` when Jev's confidence is 0.9 or more, otherwise `False`. pandas does the comparison for every row at once.
- The second line groups the rows into confident and not confident, then for each group shows how many were right (`sum`) out of how many (`count`).

The idea: if Jev is usually right when it's confident, you could let it handle those claims quickly and cheaply, and send only the uncertain ones to a slower, smarter model. Combining models like this is a common pattern.

---

## Part 4: an agent with LangChain

So far, each claim was one model call: send everything, get an answer. Now we try an **agent**: a model, with tools, in a loop. It's the same idea as `run_agent` in the setup notebook, but instead of writing the loop ourselves, we let **LangChain** do it.

### Cell 56: LangChain's way of calling a model

```python
llm = ChatOpenAI(model="openrouter/free", base_url=OPENROUTER_BASE_URL, api_key=openrouter_api_key)

messages = [...]

response = llm.invoke(messages)
display(Markdown(response.content))
```

The pirate test again, through LangChain. Compare it with cell 8:

- `ChatOpenAI(...)` is LangChain's version of the client. It takes the same address and key, plus the model name.
- `llm.invoke(messages)` sends the messages. ("Invoke" means "call" or "run".)
- The reply is simpler to read: `response.content`, rather than `response.choices[0].message.content`.

### Cell 57: the agent's two tools

```python
recorded = {}


@tool
def get_policy(policy_id: str) -> str:
    """Look up a customer's policy record: the plan, the add-ons, the purchase date, the trip and the travelers."""
    policy = policies.get(policy_id)
    return json.dumps(policy, indent=2) if policy else f"There is no policy {policy_id}"
```

- `recorded = {}` is an empty dict. It plays the part of the claims system: when the agent records a decision, it goes in here.
- `@tool` is a **decorator**: a line starting with `@` just above a function, which adds extra behavior to it. LangChain's `@tool` turns an ordinary function into a tool the model can use. It writes the JSON description for us (the one we wrote by hand in cell 19 of the setup notebook), using:
  - the function's name, as the tool's name
  - the **docstring**, as the tool's description (this is the case mentioned in the setup walkthrough, where the docstring *is* sent to the model)
  - the **type hints**, as the inputs. `policy_id: str` means "an input called `policy_id`, which is text". `-> str` means "this returns text".
- Inside, `policies.get(policy_id)` looks up the policy. `.get` is a safe lookup: if there's no such policy, it gives `None` rather than an error. Then the tool returns the policy as JSON, or a "There is no policy" message the model can read.

```python
@tool
def record_decision(claim_id: str, decision: Literal["approve", "decline", "refer"], payout: float, rationale: str) -> str:
    """Record the decision on a claim in the claims system.

    payout is the amount to pay in US dollars, or 0 for a decline or a referral.
    rationale is 2-3 sentences to explain the decision along with the relevant section of the policy.
    """
    recorded[claim_id] = {"decision": decision, "payout": payout, "rationale": rationale}
    return f"Recorded {decision} on {claim_id}"
```

This tool replaces Structured Outputs. Instead of asking for an answer in a set shape, we give the model a tool whose inputs *are* that shape: the decision (one of three words), the payout and the rationale. The model "records" its decision by calling the tool, and the tool saves it in `recorded` under the claim's id, then confirms.

This is a common pattern: tools aren't only for fetching information, they can also be how an agent takes **actions**, such as saving a decision.

### Cell 59: building the agent

```python
luna = ChatOpenAI(model="openai/gpt-6-luna", base_url=OPENROUTER_BASE_URL, api_key=openrouter_api_key, reasoning_effort="low", timeout=120, max_retries=5)

AGENT_SYSTEM_PROMPT = f"""{INSTRUCTIONS}
Use your tools to look up the customer's policy record and to record your decision.

{policy_wording}
"""


def make_claim_prompt(claim):
    """The claim alone, as JSON. The agent looks up the policy record for itself."""
    return f"""# Claim

{json.dumps(claim, indent=2)}
"""


agent = create_agent(model=luna, tools=[get_policy, record_decision], system_prompt=AGENT_SYSTEM_PROMPT)
```

- `luna` is Luna at low effort, through LangChain, so we can compare the agent fairly with `luna_low` from Part 2.
- The system prompt is the same as before, plus one line telling the model to use its tools.
- `make_claim_prompt` sends only the claim. Unlike Part 2, the policy record isn't included: the agent has to look it up with `get_policy`.
- `create_agent(...)` builds the agent from the model, the list of tools and the system prompt. Behind the scenes, it's the same loop as `run_agent` in the setup notebook: call the model, run any tool it asks for, repeat until it stops asking.

### Cell 61: one claim

```python
result = agent.invoke({"messages": [{"role": "user", "content": make_claim_prompt(claims[0])}]})

for message in result["messages"][1:]:
    message.pretty_print()
```

- `agent.invoke(...)` runs the whole loop for one claim. It takes a dict with the starting messages, and gives back a dict holding the full conversation at the end, in `result["messages"]`.
- `[1:]` means "from the second item to the end", which skips the first message (our long claim prompt) so the output stays readable.
- `message.pretty_print()` shows each message nicely. You should see the model call `get_policy`, the tool's reply, the model call `record_decision`, the tool's reply, and a short final message.

### Cell 63: the whole queue

```python
def decide_with_agent(claim):
    """Run the agent on one claim and check what it recorded against the handler's decision."""
    start = time.time()
    result = agent.invoke({"messages": [{"role": "user", "content": make_claim_prompt(claim)}]})
    answer = recorded.get(claim["claim_id"], {"decision": "nothing recorded", "payout": 0.0, "rationale": ""})
    label = labels[claim["claim_id"]]
    cost = sum(message.response_metadata["token_usage"]["cost"] for message in result["messages"] if message.type == "ai")
    return {
        ...
        "technique": "Agent",
        "claim_id": claim["claim_id"],
        **answer,
        "difficulty": label["difficulty"],
        "right": is_right(answer, label),
        ...
    }
```

This does the same job as `decide`, for the agent:

- It runs the agent on the claim.
- It finds the decision in `recorded`, not in the reply. `.get(id, default)` returns the default if the agent never called `record_decision`, so a claim with no recorded decision is marked `"nothing recorded"` and counts as wrong.
- The cost is trickier, because the agent made several model calls for one claim (usually three). The comprehension goes through every message in the conversation, keeps only the model's own messages (`message.type == "ai"`), and adds up the cost that OpenRouter attached to each one, which LangChain keeps in `response_metadata`.
- `**answer` copies the decision, payout and rationale into the result.

```python
recorded.clear()
agent_results = []
for claim in claims:
    agent_results.append(decide_with_agent(claim))

print(f"{len(recorded)} of {len(claims)} claims have a recorded decision")
```

- `recorded.clear()` empties the "claims system" first, so leftovers from cell 61 don't count.
- Then it runs the agent on every claim and reports how many actually recorded a decision.

### Cells 64 and 65: comparing the agent with a single call

```python
pd.DataFrame(luna_low + agent_results).groupby(["model", "effort", "technique"], sort=False)[["right", "cost", "seconds"]].sum()
```

```python
show_misses(agent_results, labels)
```

The first puts Luna's single-call results next to the agent's (same model, same effort), grouped by technique, so you see the difference the agent approach makes to accuracy, cost and time. The agent makes more calls per claim, so expect it to cost more and take longer. The second shows the agent's mistakes, reusing `show_misses` from cell 43.

### Cell 67: everything in one table

```python
experiments = [luna_low, luna_medium, gemini, sol, agent_results]

rows = []
for results in experiments:
    right = sum(result["right"] for result in results)
    cost = sum(result["cost"] for result in results)
    seconds = sum(result["seconds"] for result in results)
    rows.append({
        "LLM": results[0]["model"],
        "reasoning": results[0]["effort"],
        "technique": results[0]["technique"],
        "accuracy": f"{right} / {len(results)}",
        "cost": f"${cost:.4f}",
        "speed": f"{seconds / len(results):.1f} seconds a claim",
    })

pd.DataFrame(rows)
```

- `experiments` is a list of lists: each item is one experiment's full set of results. If you skipped Part 3, `sol` doesn't exist and you'll get an error, so take it out of the list, as the comment says.
- For each experiment it adds up the right answers, cost and time, then makes one row. The model name, effort and technique are the same for every result in an experiment, so it reads them from the first one, `results[0]`.
- `seconds / len(results)` is the average time per claim.
- The last line shows the final comparison table.

## Your assignment

Cell 68 sets a challenge: using the agent, find the **cheapest model that gets at least 15 out of 25 right, consistently**. To try a model, change `model="openai/gpt-6-luna"` in cell 59 (and the `"model"` label in cell 63, so the table shows the right name), then re-run cells 59 and 63–64. Run it more than once, since results vary between runs. Browse model names and prices at https://openrouter.ai/models.

## Words to remember

| Term | Meaning |
|---|---|
| **Labels** | The known right answers you check a model against. Here, the handlers' decisions. |
| **Structured Outputs** | Asking the model to reply in a fixed shape (fields and types) instead of free text. |
| **Pydantic class** | A Python description of that shape. |
| **Reasoning effort** | How much the model thinks before answering: more is usually better, slower and pricier. |
| **DataFrame** | A pandas table. |
| **Comprehension** | A one-line way to build a list, set or dict from a loop. |
| **Type hint** | A note saying what kind of value something is, such as `str` or `float`. |
| **Decorator** | A line starting with `@` above a function that adds behavior, such as `@tool`. |
| **LangChain** | A library for building agents. `create_agent` runs the tool loop for you. |
| **Technique** | Here, either a single model call ("LLM") or an agent ("Agent"). |
| **Accuracy, cost, speed** | The three numbers to compare every approach on. |
