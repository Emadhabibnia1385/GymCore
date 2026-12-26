# API, keys and MCP

Everything the panel does goes through `/api`. The same routes serve the web panel (with its
cookie), a program or an app (with a key), and an agent (over MCP, or in-process for the panel's own
assistant). There is one list of operations: the routes.

## Keys

- Made in the panel («تنظیمات» ← «اتصال و API»), shown once, stored as a SHA-256. `app/services/api_keys.py`.
- A key acts as **one person**: the coach who made it, or one student. What that person may do is asked
  on every request, so a coach taken off the owner list, or a person switched off or deleted, takes the
  key along.
- A key only reads, or reads and writes; it may expire.
- Send it as `Authorization: Bearer gck_…`. A bad key is refused with 401 even beside a good cookie.
- **Never open to a key**, whoever it acts as: signing in and passwords, the keys themselves, the
  website's key, and the assistant (`_PEOPLE_ONLY` in `app/api/web_deps.py`).
- An agent that retries does not record money twice: the same payment or expense within an hour is
  refused with 409 unless it carries `"again": true`.

## Papers

Both are drawn from the routes when asked for, and need a sign-in or a key.

| | |
|---|---|
| `GET /api/openapi.json` | OpenAPI, only what the caller's side may use |
| `GET /api/guide.md` | the guide for an agent: rules, usual orders of work, every operation |

## MCP

`POST /api/mcp`, Streamable HTTP, stateless, one JSON answer per request (`app/api/mcp.py`). It speaks
2025-03-26 to 2025-11-25 (with `initialize`) and 2026-07-28 (with `server/discover`).

```bash
claude mcp add --transport http gymcore https://YOUR-PANEL/api/mcp --header "Authorization: Bearer $GYMCORE_KEY"
```

Codex, in `~/.codex/config.toml`, with the key in the environment variable `GYMCORE_KEY`:

```toml
[mcp_servers.gymcore]
url = "https://YOUR-PANEL/api/mcp"
bearer_token_env_var = "GYMCORE_KEY"
```

An agent sees the everyday operations at once, and reaches the others with `tools_find`, `tools_run` and
`tools_delete`. A client that only connects through OAuth (ChatGPT and claude.ai on the web) cannot use a key.

## Adding an operation

Write the route, thin, with its rule in a service. It becomes a tool by itself (`app/api/tools.py`) when:

1. it is under `/api/admin/` or `/api/me/`, takes JSON and answers JSON (uploads, PDFs and pictures stay REST only);
2. it has an `operation_id`;
3. it has a Persian name and an English line for the agent: in `OPERATIONS` of `app/copy/api_texts.py`, or as
   `summary=` and the docstring of the route.

`tests/test_api_tools.py` refuses one without words. An everyday operation is also added to `CORE`. An answer that
holds what students or strangers typed is named in `OUTSIDE_WORDS`.

In-process, from a worker thread:

```python
from app.api import tools

tools.catalog("coach")                               # or "student"
tools.search("برنامه غذایی")
tools.run("student_create", {"name": "رضا"}, tools.Actor(person_id, telegram_user_id))
```
