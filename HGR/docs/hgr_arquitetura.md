# HGR v4.0 Architecture Reference

This document describes the standalone **Hierarchical Grounded Reasoning (HGR)** memory subsystem. It is based on the v4.0 implementation integrated in OPENBOT and is maintained here as a reusable Python package.

> HGR persists memory and schedules work, but it does not call an LLM or execute shell commands by itself. A host application owns those integrations and supplies a controlled coroutine when scheduled jobs need to run.

## 1. System model

```mermaid
flowchart TD
    Host[Host agent application] --> API[MemoryEnhancedAgent]
    API --> Manager[HierarchicalMemoryManager]
    Manager --> Chat[ChatHistoryManager]
    Manager --> Facts[FactsManager]
    Manager --> Steps[ContextStepsManager]
    Manager --> Crons[CronManager]
    Chat --> DB[(HGRDatabase / SQLite WAL)]
    Facts --> DB
    Steps --> DB
    Crons --> DB
    Crons -. async executor callback .-> Host
```

`MemoryEnhancedAgent` is the public facade. It creates the shared `HierarchicalMemoryManager`, which owns one `HGRDatabase` and the four feature managers.

| Layer | Responsibility | Backing store |
|---|---|---|
| Public facade | Provides a compact API for host agent loops. | Python object graph |
| Chat manager | Persists and returns a user's chat messages. | SQLite plus a per-user RAM deque |
| Facts manager | Stores, searches, recalls, formats, and extracts facts. | SQLite plus a per-user dict cache |
| Steps manager | Retains recent reasoning steps and retrieves contextual history. | RAM deque plus SQLite for important steps |
| Cron manager | Stores jobs, records execution logs, and runs an `asyncio` loop. | SQLite plus an application-owned executor |

## 2. Persistence model

`HGRDatabase` opens SQLite with `check_same_thread=False`, `row_factory=sqlite3.Row`, `PRAGMA journal_mode=WAL`, and `PRAGMA foreign_keys=ON`. Every write made through `execute` commits immediately.

| Table | Important fields | Use |
|---|---|---|
| `chat_log` | `user_id`, `role`, `content`, `timestamp`, `session_id` | Persistent conversation messages. |
| `facts` | `user_id`, `key`, `value`, `importance`, `category`, `tags` | One fact per `(user_id, key)` pair. |
| `context_steps` | `user_id`, `session_id`, `query`, `thought`, `importance`, `keywords` | Long-lived technical/reasoning context. |
| `cron_jobs` | `user_id`, `schedule`, `task_type`, `task`, `status`, `next_run` | Scheduled-task state. |
| `cron_log` | `cron_id`, `status`, `output`, `error`, `duration` | Execution audit records. |

The schema is created with `CREATE TABLE IF NOT EXISTS`; upgrading an existing database therefore preserves its current records. Hosts should still back up their database before deploying code changes.

## 3. Chat history

Each call to `add_chat_message(user_id, role, content)` writes a row to `chat_log` and updates that user's RAM cache. HGR subsequently deletes older rows for that user beyond `MemoryConfig.max_chat_history`.

On the first `get_chat_history` after a process restart, the manager reloads recent messages from SQLite into its cache and returns dictionaries shaped for common LLM clients:

```python
[
    {"role": "user", "content": "..."},
    {"role": "assistant", "content": "..."},
]
```

A session identifier is an MD5-derived value of the user ID and current date. It changes daily and is stored for traceability; it is not an authentication mechanism.

## 4. Facts

`FactsManager` stores facts by a key that is unique for each user. `store` returns `True` for a new key and `False` when an existing key is updated.

```python
agent.store_fact(
    "user_001",
    "preferred_language",
    "Python",
    importance=0.90,
    category="preference",
    tags=["language"],
)

fact = agent.facts.get("user_001", "preferred_language")
all_facts = agent.get_user_facts("user_001")
results = agent.facts.search("user_001", "Python")
selected = agent.facts.recall("user_001", category="preference")
```

The extraction helper combines a user message and assistant reply, then applies built-in local regular expressions. Its patterns cover selected Portuguese/English phrasings for names, programming-language preference, active project, location, email, and profession. It is deliberately rule-based; it is not a substitute for a privacy-reviewed information-extraction policy.

### Prompt formatting

`format_for_prompt` selects facts with importance of at least `0.3`, orders them by importance, and retains at most `max_facts_in_prompt`. `get_enhanced_system_prompt` appends this facts block to a host-supplied base prompt when content exists.

## 5. Context steps and retrieval

Hosts record steps with `record_step(user_id, query, step_data)`. HGR derives an importance score from the supplied confidence, selected importance keywords, and whether a result exists.

```python
agent.record_step("user_001", "How do I add auth?", {
    "thought": "Explain the application authentication design.",
    "action": "final_answer",
    "confidence": 0.88,
    "tool": "docs_search",
    "result": "Retrieved framework guidance.",
})
```

All steps are appended to the short-term per-user deque. A step is written to `context_steps` only if its calculated importance meets `MemoryConfig.importance_threshold`.

### Retrieval algorithm

1. HGR computes token sets after removing built-in Portuguese and English stop words.
2. It scores RAM candidates with Jaccard overlap plus a recency boost.
3. It searches persisted rows whose stored keywords match up to five query keywords, then applies Jaccard relevance and an importance boost.
4. It removes duplicate thoughts and returns the highest-scoring results.
5. If no candidate passes the minimum score, it falls back to the three newest persisted steps for the user.

The `short_term_ttl`, `medium_term_size`, and `medium_term_ttl` configuration fields are part of the v4.0 configuration surface. The current implementation does not independently evict entries from the short-term deque based on those TTL settings; capacity is enforced by the deque's maximum length.

## 6. Prompt construction flow

```mermaid
sequenceDiagram
    participant U as User
    participant H as Host application
    participant M as HGR
    participant L as LLM provider

    U->>H: New message
    H->>M: get_enhanced_system_prompt(user_id, query, base_prompt)
    M-->>H: Base prompt + available facts and context steps
    H->>M: get_chat_history(user_id)
    H->>L: Enriched prompt + chat history + message
    L-->>H: Response
    H->>M: add_chat_message(user, message)
    H->>M: add_chat_message(assistant, response)
    H->>M: extract_and_store_facts(user, message, response)
    H->>M: record_step(user, query, step_data)
```

HGR never invokes the LLM in this sequence. The host controls provider selection, credentials, authorization, content policy, and error handling.

## 7. Scheduled jobs

`CronManager` provides persistence and lifecycle management. The host must register an async executor before a job can perform work.

```python
async def executor(job):
    if job.task_type != "agent":
        raise ValueError("Unsupported task type")
    return await run_agent_job(job.task)

agent.set_cron_executor(executor)
```

| Operation | API |
|---|---|
| Create a job | `agent.crons.create(user_id, name, description, schedule, task_type, task)` |
| Read one job | `agent.crons.get(cron_id)` |
| List a user's jobs | `agent.crons.list_jobs(user_id, status=None)` |
| Pause or reactivate | `agent.crons.toggle(cron_id, user_id)` |
| Delete a job | `agent.crons.delete(cron_id, user_id)` |
| Inspect execution logs | `agent.crons.get_logs(cron_id, limit=20)` |
| Run immediately | `await agent.crons.run_now(cron_id, user_id)` |
| Start loop | `await agent.start_cron_scheduler()` |
| Stop loop | `await agent.crons.stop()` |

A successful `run_now` returns a dictionary with `status: "executed"` and `last_output`. A missing job returns `{"error": "Cron não encontrado"}` in the current implementation.

### Scheduling syntax

| Syntax | Example | Notes |
|---|---|---|
| Seconds interval | `every:30s` | Supported. |
| Minutes interval | `every:5m` | Supported. |
| Hours interval | `every:2h` | Supported. |
| Days interval | `every:1d` | Supported. |
| Five-field cron | `cron:0 8 * * *` | Uses the process's local time. |

The minimal cron parser accepts wildcard or fixed numeric values. Ranges, comma-separated lists, and step expressions are not supported. Invalid interval units fall back to one hour; hosts should validate schedules at their boundary rather than rely on that fallback.

### Execution lifecycle

When a job is due, `_tick` schedules `_run_job`. The manager creates a `cron_log` row, awaits the registered executor, stores truncated output or errors, advances `next_run`, increments `run_count`, and marks a job as `error` when its executor raises.

> Do not pass untrusted data directly to a shell or arbitrary code runner. The host executor must enforce task allowlists, user authorization, resource limits, and audit requirements.

## 8. v4.0 API migration notes

The v4.0 port replaces parts of the older standalone scheduler API.

| Older usage | v4.0 usage |
|---|---|
| `agent.crons.get_by_user(user_id)` | `agent.crons.list_jobs(user_id)` |
| `agent.crons.pause(job_id, user_id)` | `agent.crons.toggle(job_id, user_id)` when the job is active |
| `agent.crons.resume(job_id, user_id)` | `agent.crons.toggle(job_id, user_id)` when the job is paused |
| Treating `run_now` as a string | Read `await run_now(...)` as a result dictionary |
| Relying only on scored context matches | Account for fallback to the most recent persisted steps |

## 9. Operational guidance

The database path may contain private conversation and fact data. Hosts should set an appropriate filesystem location and permission model, expose user-scoped deletion controls, back up data deliberately, and avoid logging sensitive prompt contents.

The default implementation uses synchronous SQLite calls. Applications with high concurrency should test their own load profile and introduce process, connection, retry, or locking strategies appropriate to their deployment model.

## 10. Verification

From the repository root, run:

```bash
python -m py_compile HGR/*.py
python HGR/hgr.py
```

The direct module check uses a temporary SQLite database and exercises persistent chat history, automatic fact extraction, prompt enrichment, context-step recording, and an executor-backed immediate cron run.
