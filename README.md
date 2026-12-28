<div align="center">

# 💰 FinMCP

**An LLM agent that answers questions about bank statements, where every number comes from a verified tool call, not a guess.**

![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)
![MCP](https://img.shields.io/badge/MCP-Model%20Context%20Protocol-6E56CF)
![LLM](https://img.shields.io/badge/LLM-Gemini%20%7C%20Groq-F97316)
![UI](https://img.shields.io/badge/UI-Streamlit-FF4B4B?logo=streamlit&logoColor=white)
![Evals](https://img.shields.io/badge/evals-60%20questions-2EA44F)
![Status](https://img.shields.io/badge/status-in%20progress-F5C518)

</div>

> **Status: Day 9 of 15.** The data layer, MCP server, agent, chat UI and evaluation suite are done.
> Security hardening (prompt-injection testing) and deployment are next. See the [roadmap](#-roadmap).

<!-- Add a screenshot at docs/demo.png, then uncomment the next line:
![FinMCP chat UI](docs/demo.png)
-->

## ✨ Highlights

- **Answers you can check.** The chat UI shows which tools the agent called, with their arguments.
- **Measured, not assumed.** A 60-question evaluation suite with an answer key computed independently of the tools.
- **Found and fixed a real failure mode.** The evals showed the agent confidently adding up truncated search results. Moving the arithmetic into the tools took hard-question accuracy from 30-35% to 100% and cut token use by 68%.
- **Safe by construction.** Parameterized SQL, strict input validation, bounded outputs and a read-only database connection.
- **Provider-agnostic.** One OpenAI-compatible client runs on Gemini or Groq, selected by an environment variable.

## 💬 Example

> Illustrative wording; the figures come from the synthetic dataset.

```
You:     Why was my spending higher in October than in September?
Tools:   compare_months(month="2026-10", baseline_month="2026-09")
FinMCP:  October spending was Rs 59,085.75, driven mainly by shopping (Rs 49,651.94),
         which includes a Rs 45,000 Croma Electronics purchase.

You:     Which subscriptions might I have forgotten about?
Tools:   find_subscriptions()
FinMCP:  You pay for Netflix, Spotify, a gym membership and CloudNotes Pro (Rs 299/month,
         Rs 3,588/year). CloudNotes Pro is the easiest one to miss.
```

## 🏗️ Architecture

```mermaid
flowchart LR
    U["User"] --> UI["Streamlit chat UI"]
    UI --> A["Agent loop<br/>step limit, memory, retries"]
    A <--> L["LLM<br/>Gemini or Groq"]
    A <--> B["MCP client bridge"]
    B <-->|"stdio"| S["MCP server<br/>6 tools + 1 resource"]
    S --> C["core/<br/>validation + queries"]
    C --> D[("SQLite<br/>read-only")]
```

The LLM never touches the database. It can only call the tools the MCP server exposes, and every tool validates its input and queries a read-only connection.

## 🧰 MCP tools

| Tool | What it does |
|---|---|
| `search_transactions` | Filter by keyword, category, dates, amount range, debit/credit and sort order. Returns **exact totals, counts and averages over all matches**, plus a capped row list and a `truncated` flag |
| `monthly_summary` | Income and spending by category for one month, with a clear error if the month has no data |
| `compare_months` | Per-category change between two months, plus the largest transactions |
| `spending_overview` | Whole-statement view: every month, totals, average, best and worst month, savings, category shares |
| `find_subscriptions` | Recurring charges (same merchant and amount in 3+ months) with yearly cost |
| `find_anomalies` | Unusually large debits (z-score) and possible duplicate charges |

Plus one MCP **resource**, `finmcp://info`: date range, categories, sign convention and a fixed "today" date, so questions like "last month" are unambiguous and reproducible.

## 📊 Results

Measured with a 60-question suite (40 core + 20 hard) on **Gemini 3.1 Flash-Lite**. Expected answers are computed from the raw CSV, never from the tools. Each condition was run twice.

| Measure | Before | After |
|---|---|---|
| Hard multi-row questions (20) | 30-35% | **100%** |
| Hard held-out questions (5) | 20-40% | **100%** |
| Tokens per question (hard set) | ~12,000 | **~3,800** (-68%) |
| Core questions (40) | 90-98% | 95% as scored (100% after two checker-phrasing fixes) |
| Tokens per question (core set) | ~2,250 | ~2,600 (+16%) |

```
Hard-question accuracy
before  ███████░░░░░░░░░░░░░  30-35%
after   ████████████████████  100%

Tokens per question (hard set)
before  ████████████████████  ~12,000
after   ██████░░░░░░░░░░░░░░  ~3,800
```

Groq (`gpt-oss-120b`) scored 39/40 on the core suite after the checker fixes.

**What the evals found.** The search tool returned a capped list of rows, and the model added up the partial list, giving confident but wrong totals ("the average of your 20 Swiggy orders" when there were more). Asking it to be careful does not fix that. The tool now returns exact totals over all matching rows and a `truncated` flag, so the arithmetic happens in code.

**Honest caveats.**
- The suites are small (one hard question is 5 points), and the hard set was written to probe a known weakness, so it measures targeted progress, not general accuracy.
- 100% means the hard set is saturated. Held-out questions share types with the dev questions.
- Some gains came from fixing the checker, not the model. Those fixes are logged separately and verified with regression tests.
- Full history, failure analysis and raw results: [`notes/eval_log.md`](notes/eval_log.md) and [`evals/results/`](evals/results/).

## 🧠 Design decisions

- **Synthetic data with a ground-truth answer key.** `data/generate_statement.py` builds a fake statement with planted anomalies (a Rs 45,000 purchase, a duplicate charge, a forgotten subscription) and writes `data/truth.json`. It is seeded, so runs are reproducible. No real financial data is used or should ever be added.
- **Logic lives outside the server.** All business logic is in `core/` and tested without MCP or an LLM. The MCP tools are thin wrappers.
- **Errors written for the model.** Validation messages say how to fix the call, so the agent can recover on its own.
- **Bounded agent.** Step limit, retry with backoff for rate limits and network errors, truncated tool output, trimmed conversation memory.
- **Independent evals.** Held-out questions whose failures are hidden while tuning, saved raw results, and rescoring of old runs whenever the checker changes.
- **Deliberately undefended for now.** The agent has no prompt-injection defenses yet, so the Day 11 attack results have an honest baseline to compare against.
- **MCP SDK pinned to v1** (`mcp<2`). Version 2 renamed `FastMCP` to `MCPServer`; migrating is a small planned change.

## 🚀 Quick start

<details>
<summary><b>Setup</b> (Python 3.12+, developed on 3.14)</summary>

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

</details>

<details>
<summary><b>Run it</b></summary>

```bash
python -m streamlit run app.py      # web chat UI
python scripts/chat.py              # terminal chat
python -m pytest -v                 # unit tests, no API key needed
python scripts/smoke_test.py        # starts the MCP server and calls every tool, including bad inputs
```

</details>

<details>
<summary><b>Run the evaluations</b></summary>

```bash
python -m evals.run_evals --suite core --label my-run --delay 4
python -m evals.run_evals --suite hard --label my-run --delay 4
python -m evals.summary             # table of all saved runs
python -m evals.rescore             # re-score saved runs after a checker change (no API calls)
```

Options: `--provider gemini|groq`, `--only <case ids or categories>`, `--timeout <seconds>`. Held-out failure details are hidden unless you pass `--reveal`.

</details>

## 🗂️ Project structure

```
core/        db loading, categorizer, queries, input validation
server.py    MCP server (6 tools + 1 resource)
agent/       agent loop, LLM client with retry, MCP client bridge, async runner for the UI
app.py       Streamlit chat UI with tool-call trace
evals/       60 cases, independent ground truth, scorer, runner, saved results
data/        synthetic statement generator, statement.csv, truth.json
scripts/     smoke_test.py, chat.py, tool_probe.py, list_models.py
tests/       pytest suite (queries vs. answer key, validation, agent loop with fakes, scorer)
notes/       daily engineering notes and the eval log
```

## 🗺️ Roadmap

- [x] Synthetic data generator with ground-truth answer key
- [x] SQLite layer, categorizer, query functions, tests against the answer key
- [x] MCP server with 6 tools and a resource
- [x] Input validation, read-only DB access, no-data errors
- [x] LLM bridge (Gemini and Groq) and tool-selection probe
- [x] Agent loop with multi-step tool use, step limit and memory
- [x] Web chat UI with tool trace
- [x] Evaluation suite (60 questions) with baseline and held-out set
- [x] Aggregation moved into tools, with before/after measurement
- [ ] Fresh-question generalization test, provider comparison, results chart
- [ ] Prompt-injection attack set and defenses, with before/after results
- [ ] Docker and public deployment
- [ ] Demo video

## ⚠️ Limitations

- Synthetic data only; the categorizer is rule-based and tuned to this dataset.
- Free-tier LLM limits make long eval runs slow, and model names change without notice.
- The chat UI starts a fresh MCP server process per question (simple and robust, about a second slower).
- Results come from a small suite on one main model; treat differences of a few points as noise.

## 📝 Notes

Daily engineering notes, including mistakes and fixes, are in [`notes/`](notes/).
