# FinMCP

An MCP server and LLM agent for analyzing personal bank statements. Ask questions in plain English, such as *"Why was my spending higher in October?"* or *"Which subscriptions am I forgetting about?"*, and the agent answers by calling tools over verified data.

> **Status: in progress (Day 5 of 15).** The data layer, MCP server, and LLM tool-calling bridge are done. The full agent loop, web UI, evaluation suite, security hardening, and deployment are next. See the [roadmap](#roadmap).

## How it works

```
statement.csv -> SQLite -> core/ (queries + validation) -> MCP server (tools + resource)
              -> MCP client bridge -> LLM (Gemini or Llama/gpt-oss via an OpenAI-compatible API)
```

The LLM never touches the database. It can only call the tools the MCP server exposes, and each tool validates its input and queries a **read-only** database connection.

## MCP tools

- `search_transactions`: filter by keyword, category, date range, and amount range
- `monthly_summary`: income and spending by category for one month
- `compare_months`: per-category change between two months, plus the largest transactions
- `find_subscriptions`: recurring charges (same merchant and amount across 3+ months), with yearly cost
- `find_anomalies`: unusually large debits (z-score) and possible duplicate charges

It also exposes one MCP **resource**, `finmcp://info`, with the date range, categories, sign convention, and a fixed "today" date so relative questions like "last month" are unambiguous and reproducible.

## Design decisions

- **Synthetic data with a ground-truth answer key.** `data/generate_statement.py` creates a fake statement with planted anomalies (a ₹45,000 purchase, a duplicate charge, a forgotten subscription) and writes `data/truth.json`. Tests and evals check the system against it. The generator is seeded, so results are reproducible. No real financial data is used or should ever be added.
- **Logic is separate from the server.** All business logic lives in `core/` and is tested without any MCP or LLM involved. The MCP tools are thin wrappers.
- **Safe by construction.** Parameterized SQL only, strict input validation with error messages that tell the model how to fix its call, hard caps on result size, and a read-only database connection (least privilege).
- **Provider-agnostic LLM layer.** One OpenAI-compatible client works with Gemini and Groq, selected by an environment variable, so models can be compared and swapped when free-tier limits hit.
- **Tool selection is measured, not assumed.** `scripts/tool_probe.py` checks which tool and arguments a model picks for 16 questions. Findings and fixes are in [`notes/tool_probe_log.md`](notes/tool_probe_log.md).
- **MCP SDK pinned to v1** (`mcp<2`). Version 2 renamed `FastMCP` to `MCPServer`, which would break this code. Migrating is a small change planned for later.

## Project structure

```
core/        db loading, categorizer, queries, input validation
server.py    MCP server (tools + resource)
agent/       LLM client with retry, MCP client bridge
data/        synthetic statement generator, statement.csv, truth.json
scripts/     smoke_test.py (calls every tool), tool_probe.py, list_models.py
tests/       pytest suite (queries checked against truth.json, validation, bridge)
notes/       daily engineering notes and the tool probe log
```

## Setup

Requires Python 3.12+ (developed on 3.14).

```bash
git clone https://github.com/Ssshtea/finmcp.git
cd finmcp
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# Mac/Linux:          source .venv/bin/activate
python -m pip install -r requirements.txt

python data/generate_statement.py   # creates data/statement.csv and truth.json
python -m core.db                   # loads the CSV into finmcp.db
```

For the LLM features you need a free API key from [Google AI Studio](https://aistudio.google.com/apikey) or [Groq](https://console.groq.com/keys). Create a `.env` file (it is git-ignored):

```
GEMINI_API_KEY=your-key
GROQ_API_KEY=your-key
LLM_PROVIDER=gemini
GEMINI_MODEL=gemini-3.1-flash-lite
GROQ_MODEL=openai/gpt-oss-120b
```

Free-tier model names change often. Run `python scripts/list_models.py` to see what your key can use.

## Run and test

```bash
python -m pytest -v                 # unit tests, no API key needed
python scripts/smoke_test.py        # starts the MCP server and calls every tool, including bad inputs
python scripts/tool_probe.py        # asks an LLM 16 questions and checks which tool it picks
```

## Roadmap

- [x] Synthetic data generator with ground-truth answer key
- [x] SQLite layer, categorizer, query functions, tests against the answer key
- [x] MCP server with 5 tools and a resource
- [x] Input validation, read-only DB access, no-data errors
- [x] LLM bridge (Gemini and Groq) and tool-selection probe
- [ ] Agent loop with multi-step tool use and conversation memory
- [ ] Web chat UI
- [ ] Evaluation suite (40 questions with known answers) and accuracy tracking
- [ ] Prompt-injection attack set and defenses, with before/after results
- [ ] Docker and public deployment
- [ ] Demo video

## Results

*Evaluation and security results will be added here as they are measured (target: Days 8-12).*

## Notes

Daily engineering notes are in [`notes/`](notes/). They record the decisions, mistakes, and fixes made along the way.
