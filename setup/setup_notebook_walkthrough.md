# A walkthrough of the code in `setup.ipynb`

This guide goes through every code cell in the setup notebook and explains what it does. It assumes very little coding experience.

## The big picture first

The notebook builds an **AI agent**: a program that lets a language model (an "LLM") do something on its own, one step at a time. Here, the job is to find the way out of a maze that is made of web pages.

There are three pieces:

1. **The model.** A free AI model on OpenRouter. It can only read text and write text. On its own, it can't open a web page.
2. **A tool.** A small Python function, `read_web_page`, that *can* open a web page. The model can ask us to run it.
3. **A loop.** Code that keeps going back and forth: ask the model what to do, run the tool if it asks, give it the result, ask again. It stops when the model gives a final answer.

The code around the model (pieces 2 and 3) is called the **agent harness**. That's the main idea of the notebook.

A few Python basics that come up below:

- A **variable** is a name for a value: `MODEL = "openrouter/free"` stores the text `openrouter/free` under the name `MODEL`.
- A **function** is a named, reusable block of code. `def read_web_page(url):` defines one; `read_web_page("https://...")` runs it.
- A **list** is written with square brackets: `[a, b, c]`.
- A **dictionary** ("dict") is a set of named values, written with curly braces: `{"role": "user", "content": "Hi"}`. You get a value out by its name (its "key").
- Text inside `"""triple quotes"""` right under a `def` line is a **docstring**: a description of what the function does. Unlike a comment, Python keeps it with the function: `print(read_web_page.__doc__)` shows it, and VS Code shows it when you hover over the function's name. It doesn't change what the function does. Some agent frameworks send a function's docstring to the model as the tool's description; this notebook writes that description separately, in cell 19.
- Lines that start with `#` are **comments**: notes that Python ignores.

---

## Cell 6: importing the libraries

```python
import json
import os
import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from IPython.display import Markdown, display
from openai import OpenAI
```

Python on its own only does the basics. `import` brings in extra code, called **libraries** or **packages**, that other people have written. Each line loads one:

| Import | What it's for |
|---|---|
| `json` | Reading and writing JSON, a common text format for data. The model sends its tool requests as JSON. |
| `os` | Talking to your computer's operating system. Here, reading environment variables (where your key ends up). |
| `requests` | Downloading web pages. |
| `BeautifulSoup` (from `bs4`) | Taking a downloaded web page apart and pulling out just the readable text, without the HTML tags. |
| `load_dotenv` (from `dotenv`) | Reading your `.env` file. |
| `Markdown`, `display` (from `IPython.display`) | Showing formatted text (headings, bold, lists) in the notebook, instead of plain text. |
| `OpenAI` (from `openai`) | The official OpenAI library for calling AI models. It also works with OpenRouter, as you'll see. |

`import x` loads the whole library, and you use it as `x.something`. `from x import y` loads just one piece, `y`, so you can use it by its name alone.

These were installed when you ran `uv sync`, which is why the notebook needs the `.venv` kernel: that's where they live.

---

## Cell 8: checking your API key

```python
load_dotenv(override=True)
openrouter_api_key = os.getenv("OPENROUTER_API_KEY")

if openrouter_api_key and openrouter_api_key.startswith("sk-or-v1-"):
    print(f"OpenRouter API key exists and begins {openrouter_api_key[:9]}")
else:
    print("No OpenRouter API key found. Please check your .env file (Setup part 4).")
```

- `load_dotenv(override=True)` reads your `.env` file and loads each line in it as an **environment variable**: a named setting that programs on your computer can read. `override=True` means "if this setting already exists, replace it with the value from the file", so editing `.env` and re-running the cell always picks up your change.
- `os.getenv("OPENROUTER_API_KEY")` fetches the value of that setting, your key, and stores it in the variable `openrouter_api_key`. If there's no such setting, you get `None`, Python's word for "nothing".
- The `if` line checks two things: that there is a key at all, **and** that it starts with `sk-or-v1-`, as every OpenRouter key does.
- If both are true, it prints a message. `f"...{...}"` is an **f-string**: Python fills in whatever is inside the curly braces. `openrouter_api_key[:9]` means "the first 9 characters", so it shows only `sk-or-v1-` and never your full key.
- Otherwise (`else`) it prints a hint to go back and fix the `.env` file.

Why keep the key in `.env` rather than in the notebook? Notebooks get shared and committed to git. `.env` is listed in `.gitignore`, so git never picks it up and your key stays private.

---

## Cell 10: connecting to OpenRouter

```python
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
MODEL = "openrouter/free"

# Retry up to 5 times when a free model is busy
openrouter = OpenAI(base_url=OPENROUTER_BASE_URL, api_key=openrouter_api_key, timeout=120, max_retries=5)
```

- Two settings are stored in variables. Names in ALL CAPITALS are a Python habit for "this is a fixed setting".
  - `OPENROUTER_BASE_URL` is the web address of OpenRouter's API (the address programs use, as opposed to the website people use).
  - `MODEL` is which model to ask. `openrouter/free` is a special name that means "pick any free model that's available right now".
- The last line creates a **client**: an object that knows how to send requests to the AI service. It uses the `OpenAI` library but points it at OpenRouter's address instead of OpenAI's. That works because OpenRouter accepts requests in the same format as OpenAI. This is a common trick: many AI providers copy OpenAI's format so the same code works everywhere.
  - `api_key=...` passes your key so OpenRouter knows it's you.
  - `timeout=120` gives up on a request after 120 seconds.
  - `max_retries=5` tries again up to 5 times if a request fails, which helps because free models are often busy.

Nothing is sent yet. This just sets up the connection, stored in the variable `openrouter`.

---

## Cell 11: your first message to a model

```python
messages = [{"role": "user", "content": "Hi there!"}]

response = openrouter.chat.completions.create(model=MODEL, messages=messages)

print(f"Answered by {response.model}")
display(Markdown(response.choices[0].message.content))
```

- `messages` is the **conversation** so far: a list of messages, each one a dict with a `role` (who's speaking) and `content` (what they said). Right now there's one message, from the `user` (you): "Hi there!".
- `openrouter.chat.completions.create(...)` sends the conversation to the model and waits for its reply. "Chat completion" is the industry's name for "given this conversation, write the next message".
- The reply comes back in `response`. It holds a lot of detail, so we dig out the parts we want:
  - `response.model` is the name of the model that actually answered (since `openrouter/free` picks one for us).
  - `response.choices[0].message.content` is the reply's text. `choices` is a list because you *can* ask for several alternative replies; `[0]` takes the first one (Python counts from 0).
- `display(Markdown(...))` shows the reply formatted, rather than as raw text.

**Which names are ours?** `response` is a name we chose. But `choices`, `message`, `content` and `model` come from the reply format that OpenAI designed and OpenRouter copies, so we must use them exactly. Stripped down, the reply looks like this:

```json
{
  "model": "some-free-model",
  "choices": [
    {
      "index": 0,
      "finish_reason": "stop",
      "message": {"role": "assistant", "content": "Hello! How can I help you today?"}
    }
  ],
  "usage": {"prompt_tokens": 9, "completion_tokens": 10}
}
```

So `response.choices[0].message.content` reads like a folder path: the reply → its list of choices → the first one → its message → that message's text. A rough rule: names you *make up* come before `=` or after `def`, and names you *look up* come after a dot. To see the whole reply, run `print(response.model_dump_json(indent=2))` in a new cell.

An important point: **the model has no memory between calls.** Each time, you send the whole conversation, and it writes the next message. Everything the agent does later depends on this.

---

## Cell 13: the tool, `read_web_page`

```python
MAZE_URL = "https://maze.edwarddonner.com"

def read_web_page(url):
    """Read a web page in the maze and return the text on the page, without the HTML"""
    print(f"Reading web page: {url}")
    if not url.startswith(MAZE_URL):
        return f"Sorry, this tool can only read pages in the maze. Please ask for a URL that starts with {MAZE_URL}"
    response = requests.get(url, timeout=20)
    page = BeautifulSoup(response.text, "html.parser")
    return page.body.get_text(separator="\n", strip=True)
```

This is an ordinary Python function. It takes one input, `url`, and gives back (`return`s) some text.

1. It prints which page it's reading, so you can follow along.
2. **A safety check.** If the address doesn't start with the maze's address, it doesn't fetch it. Instead, it returns a polite message telling the model which addresses it may use. This is a **guardrail**: the model can only do what our code allows. Note that it *returns* a message rather than crashing, so the model can read the message and correct itself.
3. `requests.get(url, timeout=20)` downloads the page (giving up after 20 seconds).
4. `BeautifulSoup(response.text, "html.parser")` reads the page's HTML, the code that makes up a web page, and turns it into something we can search through.
5. `page.body.get_text(separator="\n", strip=True)` pulls out only the visible text from the page's body, puts each piece on its own line (`"\n"` means "new line"), and trims extra spaces. The model doesn't need the HTML tags, and leaving them out saves a lot of tokens (and money, with paid models).

## Cells 15 and 17: trying the tool by hand

```python
print(read_web_page("https://maze.edwarddonner.com"))
```

```python
print(read_web_page("https://edwarddonner.com"))
```

Before handing the tool to a model, we test it ourselves. The first call reads the maze's front page. The second tries an address outside the maze, so you can see the guardrail's "Sorry, this tool can only read pages in the maze" reply.

Testing a tool by hand first is good practice: if the tool is broken, the agent will be too, and it's much easier to spot the problem here.

---

## Cell 19: describing the tool to the model

```python
read_web_page_json = {
    "type": "function",
    "function": {
        "name": "read_web_page",
        "description": "Read a web page and return the text on the page",
        "parameters": {
            "type": "object",
            "properties": {
                "url": {"type": "string", "description": "The full URL of the web page to request"},
            },
            "required": ["url"],
        },
    },
}

tools = [read_web_page_json]
```

The model can't see our Python code, and it can't run anything. So we give it a **description** of the tool, in a standard format (JSON schema). It's like a menu: here's a tool you can ask for, here's what it does, and here's what to fill in.

- `name`: what the tool is called. It matches our function's name.
- `description`: what it does, in plain English. The model reads this to decide *when* to use the tool, so good descriptions matter.
- `parameters`: the inputs it takes. Here, one input called `url`, which is a `string` (text), with its own description. `required` says the model must always provide it.

`tools` is a list holding the description. It's a list because an agent can have many tools; ours has one.

---

## Cell 21: running a tool the model asked for

```python
def handle_tool_call(tool_call):
    """Run the tool that the model asked for and package the result as a message"""
    try:
        arguments = json.loads(tool_call.function.arguments)
        result = read_web_page(**arguments)
    except Exception as error:
        result = f"The tool call failed: {error}"
    return {"role": "tool", "tool_call_id": tool_call.id, "content": result}
```

When the model wants to use the tool, it doesn't run it. It replies with a **tool call**: a request saying "please run `read_web_page` with `url` set to this". This function carries out that request.

- `tool_call.function.arguments` is the model's inputs, as JSON text, something like `'{"url": "https://maze.edwarddonner.com/room2"}'`.
- `json.loads(...)` turns that text into a Python dict: `{"url": "https://maze.edwarddonner.com/room2"}`.
- `read_web_page(**arguments)` runs our function. The `**` unpacks the dict, so it's the same as writing `read_web_page(url="https://maze.edwarddonner.com/room2")`.
- `try` / `except`: if anything goes wrong (the model sent broken JSON, the website was down), Python would normally stop with an error. Instead, we catch the error and turn it into a message, "The tool call failed: ...". The model reads that and can try something else. Agents should report problems back to the model, not crash.
- Finally, it returns a new message with the role `tool`. The `tool_call_id` links this result to the request it answers, because a model can ask for several tools at once.

---

## Cell 23: the model asks for the tool

```python
messages = [{"role": "user", "content": "Please read https://maze.edwarddonner.com and tell me what it says. Just describe the page for now, without going into the maze."}]

response = openrouter.chat.completions.create(model=MODEL, messages=messages, tools=tools)
message = response.choices[0].message

print(f"Answered by {response.model}")
print(f"Finish reason: {response.choices[0].finish_reason}")
print(message.tool_calls)
```

This is like cell 11, with one difference: `tools=tools`. Now the model knows the tool exists.

The model can't read the page itself, so instead of answering it replies with a tool call. Two things show this:

- `finish_reason` is `tool_calls`. It means "I stopped because I want a tool run", rather than `stop`, which means "here's my answer".
- `message.tool_calls` holds the request: the tool's name and the URL it wants.

## Cell 25: giving the model the result

```python
messages.append(message)
for tool_call in message.tool_calls:
    messages.append(handle_tool_call(tool_call))

response = openrouter.chat.completions.create(model=MODEL, messages=messages, tools=tools)

print(f"Answered by {response.model}")
display(Markdown(response.choices[0].message.content))
```

- `messages.append(message)` adds the model's tool request to the conversation. (`append` adds an item to the end of a list.)
- The `for` loop goes through each tool call the model made (usually just one), runs it with `handle_tool_call`, and adds the result to the conversation.
- Then we call the model again with the whole conversation. It now goes: your question, the model's tool request, the page's text. With the text in front of it, the model can describe the page.

That's one full **round trip**: model asks → we run the tool → model answers. To walk a maze it needs many round trips, one per room. Doing that by hand would be tedious, which is where the loop comes in.

---

## Cell 28: the system prompt

```python
SYSTEM_PROMPT = """
You are an agent that completes tasks by using your tools, one step at a time.
Your replies are displayed as Markdown, so format them in Markdown with headings, bold text and lists.
Put any map or diagram in a code block so that it lines up. Do not use emojis.
"""
```

A **system prompt** is a set of standing instructions that goes at the start of every conversation, with the role `system`. The model treats it as guidance for how to behave, separate from the user's task. This one tells it to work step by step with its tools and to format its replies so they look good in the notebook.

Triple quotes (`"""`) let a piece of text run over several lines.

---

## Cell 30: the agent loop, `run_agent`

```python
def run_agent(task, max_steps=25):
    """Call the model in a loop, running the tool whenever it asks, until it gives a final answer"""
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": task},
    ]
    for step in range(1, max_steps + 1):
        response = openrouter.chat.completions.create(model=MODEL, messages=messages, tools=tools)
        message = response.choices[0].message
        print(f"Step {step} answered by {response.model}")

        text = (message.content or "").strip()
        if text:
            display(Markdown(text))

        if message.tool_calls:
            messages.append(message)
            for tool_call in message.tool_calls:
                messages.append(handle_tool_call(tool_call))
        elif text:
            return
        else:
            print("The reply was empty, so we ask again")

    print("The agent ran out of steps")
```

This is the heart of the notebook: cells 23 and 25, wrapped in a loop. **This is the agent.**

- `def run_agent(task, max_steps=25):` takes a task (what you want done) and an optional limit on steps. `max_steps=25` is a **default value**: if you don't say otherwise, it's 25.
- It starts the conversation with the system prompt and your task.
- `for step in range(1, max_steps + 1):` repeats the indented block for step 1, 2, 3 ... up to 25. (`range` stops *before* its second number, hence the `+ 1`.)

Each time round the loop:

1. **Ask the model** what to do next, giving it the whole conversation so far.
2. **Show any text** it wrote. `(message.content or "").strip()` means "take the reply's text, or empty text if there isn't any, and trim off spaces". This guards against the reply being `None`.
3. **Decide what happens next**, with three cases:
   - **The model asked for a tool** (`if message.tool_calls:`): add its request to the conversation, run the tool, add the result, and go round again.
   - **The model wrote text and asked for no tool** (`elif text:`): that's its final answer, so `return` ends the function. (`elif` means "else if".)
   - **The model sent back nothing at all** (`else:`): free models sometimes do this. Print a note and go round again to ask once more.

If 25 steps pass without a final answer, the loop ends and it prints "The agent ran out of steps". This limit is a **safety stop**: without it, a confused model could keep going forever and use up your free requests.

Notice how small this is. An "AI agent" is the model, plus tools, plus this loop. Agent frameworks add plenty on top, but underneath they all work this way.

---

## Cell 32: into the maze

```python
run_agent("Have a look at https://maze.edwarddonner.com and do what it says.")
```

One line runs the whole agent. The task is vague on purpose: "do what it says". The model reads the front page, works out that it should find its way out of the maze, and then, step by step, reads each room, picks an exit, backs out of dead ends and keeps going until it finds the message at the end.

You'll see `Step 1 answered by ...`, `Reading web page: ...` and so on as it goes. Different free models may answer different steps. That works because each step sends the whole conversation, so whichever model picks it up knows everything that's happened so far.

---

## Try it yourself

The notebook suggests two experiments:

- **Run cell 32 again.** Models make choices, so the route will probably differ.
- **Change `MODEL`** in cell 10 to a specific free model from https://openrouter.ai/models?max_price=0 (for example, copy a model's ID from that page), re-run cell 10, then run cell 32 again. Compare how many steps different models take.

Bear in mind that a free OpenRouter account allows 50 requests a day to free models, and one run through the maze uses 10 to 15.

## Words to remember

| Term | Meaning |
|---|---|
| **LLM / model** | The AI that reads text and writes text. |
| **API key** | A secret password that lets your code use a service. Keep it in `.env`. |
| **Client** | The object in your code that sends requests to the AI service (`openrouter`). |
| **Messages** | The conversation, as a list. The model sees the whole list every time. |
| **System prompt** | Standing instructions at the start of the conversation. |
| **Tool** | A function the model can ask your code to run. |
| **Tool call** | The model's request to run a tool, with its inputs. |
| **Agent loop** | Ask the model → run any tool it asks for → repeat until it answers. |
| **Agent harness** | All the code around the model: tools, loop, prompts, safety checks. |
