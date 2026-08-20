# HGR — Hierarchical Grounded Reasoning

**HGR** is a dependency-free, persistent memory system for AI agents. It combines an SQLite database in WAL mode with in-memory caches so a host application can retain chat history, user facts, relevant reasoning steps, and scheduled-job state across restarts.

> HGR is a library. It stores and retrieves state locally; the host application remains responsible for calling an LLM and for providing a safe executor for scheduled work.

| Capability | HGR v4.0 behavior |
|---|---|
| Conversation memory | Stores per-user chat history in SQLite and lazily rebuilds the RAM cache. |
| User facts | Stores key–value facts, supports search/recall, and extracts selected facts with local regex patterns. |
| Context retrieval | Keeps recent reasoning steps in RAM and persists important steps for cross-session retrieval. |
| Prompt enrichment | Adds known facts and relevant prior steps to a host application's base system prompt. |
| Scheduling | Provides an `asyncio` scheduler with interval and limited five-field cron expressions. |
| Dependencies | Uses only Python's standard library. |

## Requirements and setup

HGR supports **Python 3.10+** and uses only the standard library. Clone the repository and run your application from the repository root, or otherwise place the repository root on `PYTHONPATH`.

```bash
git clone https://github.com/RokoOfficial/HGR.git
cd HGR
python -m py_compile HGR/*.py
```

The package exports its public API from `HGR/__init__.py`:

```python
from HGR import MemoryConfig, MemoryEnhancedAgent

agent = MemoryEnhancedAgent(
    MemoryConfig(db_path="agent_memory.db")
)
```

## Quick start

The following example records a conversation, captures a fact, records an agent step, and builds an enriched prompt for the next request.

```python
from HGR import MemoryEnhancedAgent

agent = MemoryEnhancedAgent()
user_id = "user_001"

agent.add_chat_message(user_id, "user", "My name is Ana and I work with Python.")
agent.add_chat_message(user_id, "assistant", "Nice to meet you, Ana.")

# Extract selected facts with local regexes. Call after a completed turn.
created_keys = agent.extract_and_store_facts(
    user_id,
    "My name is Ana and I work with Python.",
    "Nice to meet you, Ana.",
)

agent.record_step(user_id, "How should I organize this service?", {
    "thought": "The user needs a maintainable API layout.",
    "action": "final_answer",
    "confidence": 0.90,
    "result": "Recommended a layered service structure.",
})

base_prompt = "You are a helpful assistant."
system_prompt = agent.get_enhanced_system_prompt(
    user_id,
    "How should I organize this service?",
    base_prompt,
)

print(created_keys)
print(system_prompt)
```

## Architecture

HGR uses a single SQLite file by default (`agent_memory.db`). SQLite WAL mode allows a reader to continue while another connection writes, subject to SQLite's normal locking constraints.

```text
MemoryEnhancedAgent
        │
        ▼
HierarchicalMemoryManager
 ├── ChatHistoryManager
 ├── FactsManager
 ├── ContextStepsManager
 └── CronManager
        │
        ▼
HGRDatabase (SQLite / WAL)
```

| Store | Purpose | Retention behavior |
|---|---|---|
| `chat_log` | Per-user conversation history | Keeps the most recent `max_chat_history` rows per user. |
| `facts` | Persistent user or project facts | Retained until explicitly deleted. |
| `context_steps` | Important reasoning/action steps | Persisted only when computed importance meets the configured threshold. |
| `cron_jobs` | Scheduled-job definitions and state | Retained until explicitly deleted. |
| `cron_log` | Scheduled-job execution history | Retained until managed by the host application. |

## Configuration

```python
from HGR import MemoryConfig, MemoryEnhancedAgent

config = MemoryConfig(
    db_path="data/agent_memory.db",
    short_term_size=30,
    short_term_ttl=3600,
    medium_term_size=100,
    medium_term_ttl=86400,
    min_relevance_score=0.05,
    importance_threshold=0.30,
    max_chat_history=200,
    chat_history_to_llm=40,
    max_facts_in_prompt=20,
    cron_tick_interval=30,
)
agent = MemoryEnhancedAgent(config)
```

| Setting | Default | Meaning |
|---|---:|---|
| `db_path` | `agent_memory.db` | Path to the SQLite database. |
| `short_term_size` | `30` | Maximum RAM reasoning steps cached per user. |
| `short_term_ttl` | `3600` | Short-term TTL configuration in seconds. |
| `medium_term_size` | `100` | Medium-term configuration capacity. |
| `medium_term_ttl` | `86400` | Medium-term TTL configuration in seconds. |
| `min_relevance_score` | `0.05` | Minimum Jaccard-based relevance score before fallback retrieval. |
| `importance_threshold` | `0.30` | Minimum computed importance required to persist a context step. |
| `max_chat_history` | `200` | Maximum stored chat messages per user. |
| `chat_history_to_llm` | `40` | Default number of history messages returned to the host application. |
| `max_facts_in_prompt` | `20` | Maximum facts formatted into the prompt context. |
| `cron_tick_interval` | `30` | Scheduler polling interval in seconds. |

## Public API

### Chat history and prompt enrichment

```python
agent.add_chat_message(user_id, "user", "Hello")
agent.add_chat_message(user_id, "assistant", "Hello. How can I help?")

messages = agent.get_chat_history(user_id, last_n=20)
deleted_count = agent.clear_chat_history(user_id)

system_prompt = agent.get_enhanced_system_prompt(
    user_id, query, base_prompt
)
```

`get_enhanced_system_prompt` returns `base_prompt` unchanged when no stored facts or context steps are available. Otherwise, it appends a facts block and relevant prior-step context.

### Facts

```python
agent.store_fact(
    user_id,
    key="preferred_language",
    value="Python",
    importance=0.90,
    category="preference",
    tags=["language"],
)

facts = agent.get_user_facts(user_id)
selected = agent.facts.recall(
    user_id, category="preference", min_importance=0.50
)
search_results = agent.facts.search(user_id, "Python")
agent.facts.delete(user_id, key="preferred_language")
```

`extract_and_store_facts` applies built-in Portuguese/English-oriented regular expressions for selected names, programming-language preferences, active projects, locations, email addresses, and professions. It performs no network calls and returns only **newly created** fact keys; an existing fact may still be updated.

### Context steps

```python
agent.record_step(user_id, "How do I add authentication?", {
    "thought": "Explain the selected authentication flow.",
    "action": "tool_call",
    "confidence": 0.85,
    "tool": "documentation_search",
    "result": "Retrieved the framework authentication guide.",
})
```

HGR computes step importance from confidence, selected keywords, and the presence of a result. Steps at or above `importance_threshold` are persisted. Retrieval first considers keyword relevance; if no scored candidate exists, it falls back to the most recent persisted steps for that user.

### Scheduled jobs

The scheduler does not execute commands itself. Register an async executor in the host application, validate task data there, and ensure it enforces the application's authorization and security policy.

```python
import asyncio
from HGR import MemoryEnhancedAgent

async def executor(job):
    # Validate job.task_type and job.task before performing any work.
    if job.task_type != "agent":
        raise ValueError("Only agent jobs are enabled by this host")
    return f"Handled scheduled task: {job.task}"

async def main():
    agent = MemoryEnhancedAgent()
    agent.set_cron_executor(executor)

    job = agent.crons.create(
        user_id="user_001",
        name="Daily summary",
        description="Create a daily activity summary",
        schedule="cron:0 8 * * *",
        task_type="agent",
        task="Create a summary of today's activity.",
    )

    result = await agent.crons.run_now(job.id, "user_001")
    print(result)  # {"status": "executed", "last_output": "..."}

    await agent.start_cron_scheduler()
    # Keep the host application's event loop alive while scheduling is needed.

asyncio.run(main())
```

| Schedule format | Example | Meaning |
|---|---|---|
| Seconds interval | `every:30s` | Runs every 30 seconds. |
| Minutes interval | `every:5m` | Runs every five minutes. |
| Hours interval | `every:2h` | Runs every two hours. |
| Days interval | `every:1d` | Runs every day. |
| Five-field cron | `cron:0 8 * * *` | Runs at 08:00 local server time. |

The built-in cron parser supports wildcards and fixed values. It does not support cron ranges, lists, or step expressions.

## Operational notes

HGR stores data locally in the database path you configure. The library does not contact external services. Host applications should protect the database file, isolate `user_id` values appropriately, validate scheduled tasks before execution, and define retention or deletion routines appropriate for their environment.

To erase one user's main stored data, clear their chat history and delete their facts. Context steps and scheduled-job records can be removed with application-owned SQL or management flows.

```python
agent.clear_chat_history(user_id)
agent.facts.delete(user_id, delete_all=True)
```

## Documentation

The detailed design and examples are maintained alongside the module:

| Document | Description |
|---|---|
| [Architecture reference](HGR/docs/hgr_arquitetura.md) | Components, database schema, retrieval behavior, and scheduler lifecycle. |
| [Practical examples](HGR/docs/exemplos.md) | Focused integration examples for chat, facts, context steps, and scheduled jobs. |
| [License](LICENSE) | MIT License. |

## Development checks

```bash
python -m py_compile HGR/*.py
python HGR/hgr.py
```

The direct module run exercises local chat, fact, context, and scheduled-job behavior with a temporary SQLite database.

## License

This project is released under the [MIT License](LICENSE).
