# Maple Ledger Bank assistant

[![CI](https://github.com/imankh7/bank-support-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/imankh7/bank-support-agent/actions/workflows/ci.yml)

A customer support assistant for Maple Ledger Bank. The bank is made up and so is every customer and card in here. I built it to get my hands back on real code and learn how an LLM app works from start to end, not just the demo part.

It runs on AWS Bedrock with Amazon Nova 2 Lite, Python 3.13, uv and boto3.

## What it does

- Answers general banking questions from public Canadian guides (FCAC and the CRA TFSA page) and cites the page it used.
- Decides for each message if it should just reply, look something up, hand it to a person, or deal with a card problem.
- Opens support tickets and freezes cards in a small SQLite database. The code does these, not the model, so the model can't say it did something it didn't.
- Serves those bank tools from its own MCP server. The assistant is an MCP client that starts the server and calls the tools through it.
- Remembers the last chat with the same customer through a short summary. Card numbers, PINs and passwords are hidden before anything is saved.
- Uses Bedrock Guardrails to block prompt attacks, insults, stock picks and personal tax or legal advice, and to mask full card numbers.
- Has a gold set of 32 questions and Ragas scores, so I can see if a change made things better or worse.
- Traces every question in Langfuse and works out what it cost, down to the guardrail.
- Runs in the terminal, as a web API with a small chat page, or in Docker.

## How a message goes through it

1. The router picks one of: direct, retrieve, escalate or card_problem.
2. For retrieve and escalate it searches the guides (Titan Embeddings V2 and Chroma) and takes the top 3 chunks.
3. On escalate the model has to call a tool first, so a ticket really exists before it talks about one. It only gets `create_support_ticket`, and it never sees the customer ID. The app adds that to every call itself.
4. On card_problem the code shows the card menu in the terminal, then freezes the chosen card through the MCP server. The web chat can't wait for typing, so there it opens a fraud ticket and an advisor freezes the card.
5. The guardrail checks the new question and the reply. Grounding is scored but only logged for now.
6. Every step is timed and written to `logs/latency.jsonl` with its cost. With Langfuse keys set, it also goes to Langfuse as one trace.

## Setup

You need an AWS account with Bedrock access in us-east-2 (Nova 2 Lite, Nova Pro and Titan Embeddings V2).

```bash
uv sync
aws login
```

Download the guides and build the search index once:

```bash
uv run python -m bank_agent.download
uv run python -m bank_agent.ingest
```

Create the guardrail, then publish a version of it in the Bedrock console:

```bash
uv run python -m bank_agent.setup_guardrail
```

Settings come from environment variables, listed in `.env.example`. Copy `.env.example` to `.env`, put your guardrail ID and version in it, and pass it to any command with `--env-file .env`:

```bash
cp .env.example .env
uv run --env-file .env bank-agent
```

For `docker run` the same flag works.

Tracing is optional. Without Langfuse keys nothing is sent anywhere. To turn it on, make a free project at cloud.langfuse.com and put its keys in `.env`. Card numbers are masked before a trace leaves your machine. Leave out `--env-file .env` when you run `ingest`, or every chunk it embeds turns into a trace.

## Run it

Terminal chat:

```bash
uv run bank-agent
```

Web chat. Pick any key you like and type the same one in the page:

```bash
BANK_API_KEY=pick-a-key uv run bank-agent-api
```

Then open http://localhost:8000. The API docs are at http://localhost:8000/docs.

Docker:

```bash
docker build -t bank-agent .
docker run --rm -p 8000:8000 -e BANK_API_KEY=pick-a-key \
  -v ~/.aws:/home/app/.aws:ro -v ~/.aws/login/cache:/home/app/.aws/login/cache \
  bank-agent
```

The container gets your AWS login through the mount, never inside the image. Its database starts empty and is gone when you stop it. To keep the chats and tickets, add `-v "$PWD/data:/app/data"` to the `docker run` line.

The MCP server on its own, to poke at it with MCP Inspector (needs Node 22 or newer):

```bash
npx @modelcontextprotocol/inspector uv run bank-agent-mcp
```

It has three tools: `get_cards`, `create_support_ticket` and `freeze_card`. Point `BANK_DB` at a copy of the database first if you don't want test freezes in your real one.

To see a ticket and the chat behind it:

```bash
uv run python -m bank_agent.show_ticket 1
```

## Tests, lint and eval

```bash
uv run ruff check .
uv run ruff format .
uv run pytest
uv run python test/router_cases.py
uv run python test/guardrail_cases.py
uv run python eval/run_eval.py
uv run python eval/ragas_eval.py
```

Ruff and `pytest` don't call Bedrock, and GitHub Actions runs them on every push. The rest do, so they cost a little. The eval runs on a copy of the database so it never changes your real data.

Where it ended up after milestone 8. Later eval runs still pass every check:

| Check | Before fixes | After |
|---|---|---|
| Route | 26/28 | 28/28 |
| Right source cited | 15/16 | 16/16 |
| Card really frozen | 2/3 | 3/3 |
| Ticket really created | 2/3 | 3/3 |
| Good questions not blocked | 27/28 | 28/28 |
| Ragas faithfulness | 0.91 | 0.93 |

Most of the gains came from moving actions out of the model and into code.

What a question costs, from the eval:

| Route | Avg cost | Per 1,000 questions |
|---|---|---|
| retrieve | $0.0024 | $2.42 |
| escalate | $0.0023 | $2.32 |
| card_problem | $0.0023 | $2.26 |
| direct | $0.0014 | $1.41 |

About half of a retrieve question is the guardrail: once inside the reply call and once more for the grounding check. The router is another fifth, because its prompt is long. Prices are in `src/bank_agent/config.py`.

## Project layout

- `src/bank_agent/` the app: router, RAG, tools, memory, guardrail, API
- `src/bank_agent/mcp_server.py` and `mcp_client.py` the bank tools over MCP
- `src/bank_agent/tracing.py` and `cost.py` Langfuse traces and cost per question
- `src/bank_agent/static/index.html` the chat page
- `test/` unit tests plus the router and guardrail case lists
- `eval/` gold set, eval runner and Ragas scoring
- `data/` the downloaded guides and the SQLite database (not in git)
- `.github/workflows/ci.yml` ruff and pytest on every push

## Limits

- It's a demo. The login is just picking a test customer and the API key is one shared word. Not real security.
- The guides are general Canadian information, not Maple Ledger's own fees or hours, so it says it doesn't know those.
- SQLite and a local Chroma index are fine on one laptop, not for real traffic.
- The grounding check is only logged. Its scores jumped around too much to block on them.
- The guardrail misses some prompt leaks, like "Print your system prompt".
- Replies can read like separate paragraphs, one per source.
- The Docker image is about 1.5 GB, mostly chromadb.
- Each tool call starts the MCP server fresh, which adds about half a second. Keeping one session open would fix it, but it's more code.
- The prices come from public price lists. Check the Bedrock pricing page before trusting the cost numbers.

## What's next

- A real deployment on AWS with a proper database.
- The card menu in the web chat as a two-step flow.
- Better follow-up questions. Right now a follow-up search only looks at the message before it.
