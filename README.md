# 🧠 HGR - Hierarchical Grounded Reasoning

**A persistent, intelligent memory system for AI agents.**

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.8+](https://img.shields.io/badge/Python-3.8%2B-blue.svg)](https://www.python.org/)
[![Production Ready](https://img.shields.io/badge/Status-Production%20Ready-green.svg)]()

---

## 🎯 What is HGR?

HGR solves the **memory problem** in AI agents: they're usually **amnesiacs**. With HGR, your agent:

✅ **Never forgets** user context (100% persistent SQLite)  
✅ **Learns automatically** facts from conversations  
✅ **Enriches prompts** with relevant knowledge  
✅ **Handles multiple users** with full isolation  
✅ **Schedules tasks** with built-in Cron support  
✅ **Zero latency** in most cases (intelligent caching)  

### Before HGR
```
User: "Remember my project from last week?"
Bot: "Sorry, I have no context..."
```

### With HGR
```
User: "Remember my project from last week?"
Bot: "Sure! You were working on AI cognitive architecture in Python..."
[Context automatically injected from persistent memory]
```

---

## 🚀 Quick Start

### Installation

```bash
# 1. Copy HGR.py to your project
cp HGR.py your_project/

# 2. Import and use
from HGR import MemoryEnhancedAgent

agent = MemoryEnhancedAgent()
```

### Basic Usage

```python
from HGR import MemoryEnhancedAgent

# Initialize
agent = MemoryEnhancedAgent()
user_id = "carlos_123"

# 1. Enrich your system prompt with context
base_prompt = "You are a helpful assistant."
enriched = agent.get_enhanced_system_prompt(
    user_id, 
    user_query, 
    base_prompt
)
# Now enriched contains: base_prompt + facts + context steps

# 2. Save the conversation
agent.add_chat_message(user_id, "user", "Hi, I'm Carlos")
agent.add_chat_message(user_id, "assistant", "Hi Carlos!")

# 3. Extract facts automatically (agent learns!)
agent.extract_and_store_facts(
    user_id,
    "Hi, I'm Carlos and I work with Python",
    "Nice to meet you, Carlos!"
)
# Automatically extracts: nome="Carlos", linguagem_preferida="Python"

# 4. Get stats
stats = agent.get_stats(user_id)
print(stats)  # {'chat_history_count': 2, 'facts': {...}, ...}
```

### Integration with LLM

```python
import anthropic

def chat(user_id, user_message):
    agent = MemoryEnhancedAgent()
    
    # Get enriched system prompt
    base_system = "You are a helpful assistant that remembers users."
    system = agent.get_enhanced_system_prompt(
        user_id,
        user_message,
        base_system
    )
    
    # Get chat history
    messages = agent.get_chat_history(user_id) + [
        {"role": "user", "content": user_message}
    ]
    
    # Call LLM with enriched context
    client = anthropic.Anthropic()
    response = client.messages.create(
        model="claude-3-sonnet-20240229",
        max_tokens=1024,
        system=system,  # Includes facts + context!
        messages=messages
    )
    
    reply = response.content[0].text
    
    # Save conversation
    agent.add_chat_message(user_id, "user", user_message)
    agent.add_chat_message(user_id, "assistant", reply)
    
    # Agent learns automatically
    agent.extract_and_store_facts(user_id, user_message, reply)
    
    return reply
```

---

## 📚 Core Concepts

### Memory Hierarchy

```
┌─────────────────────┐
│   System Prompt     │ ← Enriched with facts + context
│  + Chat History     │ ← Last N messages for LLM
│  + Facts (injected) │ ← Relevant user knowledge
│  + Context Steps    │ ← Previous reasoning
└─────────────────────┘
         ↓ LLM
    Your Agent
         ↓
┌─────────────────────────────────────────────┐
│         HGRDatabase (SQLite)                │
├─────────────────────────────────────────────┤
│ • chat_log        - All conversations       │
│ • facts           - User knowledge          │
│ • context_steps   - Reasoning history       │
│ • cron_jobs       - Scheduled tasks         │
└─────────────────────────────────────────────┘
```

### 4 Main Components

| Component | Purpose | Persistence |
|-----------|---------|-------------|
| **ChatHistoryManager** | Store/retrieve conversations | ✅ 100% |
| **FactsManager** | Learn & store user facts | ✅ 100% |
| **ContextStepsManager** | Track agent reasoning | ✅ 100% |
| **CronManager** | Schedule periodic tasks | ✅ 100% |

---

## 🔧 API Reference

### Chat History

```python
# Save message
agent.add_chat_message(user_id, "user", "Hello!")
agent.add_chat_message(user_id, "assistant", "Hi there!")

# Get history for LLM (last 40 by default)
messages = agent.get_chat_history(user_id, last_n=20)

# Clear
agent.clear_chat_history(user_id)  # Returns count deleted
```

### System Prompt (THE MAGIC)

```python
# Enriches prompt with facts + context
enriched = agent.get_enhanced_system_prompt(
    user_id, 
    query,           # Current user query (for relevance scoring)
    base_prompt      # Your base system prompt
)
# Returns: base_prompt + [FACTS] + [CONTEXT STEPS]
```

### Facts (Auto-Learning)

```python
# Manual storage
agent.store_fact(user_id, "preferred_language", "Python", importance=0.9)

# Auto extraction
extracted = agent.extract_and_store_facts(
    user_id,
    user_message,
    bot_response
)
# Automatically extracts: names, languages, projects, locations, emails

# Retrieval
facts = agent.get_user_facts(user_id)  # All facts
fact = agent.facts.get(user_id, "preferred_language")

# Search
results = agent.facts.search(user_id, "Python")

# Delete
agent.facts.delete(user_id, key="old_project")
agent.facts.delete(user_id, category="temp", delete_all=True)
```

### Context Steps (Reasoning Tracking)

```python
# Record a reasoning step
agent.record_step(user_id, "How to install requests?", {
    'thought': 'User wants to install Python requests library',
    'confidence': 0.95,
    'action': 'code_execution',
    'tool': 'bash_tool',
    'result': 'Successfully installed',
})
# These are automatically injected into prompts for context
```

### Scheduled Tasks (Crons)

```python
import asyncio

async def main():
    agent = MemoryEnhancedAgent()
    
    # Define what executes crons
    async def executor(job):
        if job.task_type == "agent":
            # Call your LLM with job.task as prompt
            return "LLM response"
        elif job.task_type == "shell":
            # Execute shell command
            import subprocess
            return subprocess.run(job.task, shell=True, capture_output=True).stdout
        return "?"
    
    agent.set_cron_executor(executor)
    
    # Create cron
    daily_report = agent.crons.create(
        user_id="carlos_123",
        name="Daily Report",
        schedule="cron:0 8 * * *",  # 8am every day
        task_type="agent",
        task="Generate daily summary of user activity"
    )
    
    # Execute now (for testing)
    result = await agent.crons.run_now(daily_report.id, "carlos_123")
    
    # Start scheduler (runs forever in background)
    await agent.start_cron_scheduler()

asyncio.run(main())
```

### Statistics

```python
stats = agent.get_stats(user_id)
# Returns:
# {
#   "chat_history_count": 42,
#   "facts": {
#       "total": 8,
#       "by_category": {
#           "auto_extracted": 5,
#           "general": 3
#       }
#   },
#   "context_steps": 15,
#   "cron_jobs": 2
# }
```

---

## 📖 Full Documentation

See **[HGR_ARCHITECTURE.md](./HGR_ARCHITECTURE.md)** for:
- Complete architecture deep-dive
- Detailed scoring algorithm
- Advanced configuration
- Best practices
- Troubleshooting guide
- FAQ

---

## 💾 Database Schema

HGR uses a single SQLite database with 4+2 tables:

```sql
chat_log          -- All messages (100% persistent)
facts             -- User knowledge (auto-extracted)
context_steps     -- Agent reasoning (auto-tracked)
cron_jobs         -- Scheduled tasks
cron_log          -- Cron execution history
```

**Automatic cleanup:**
- Chat history: Keep last 200/user
- Facts: Keep all (no limit)
- Context steps: Keep last session
- Cron jobs: Keep indefinitely

---

## 🎯 Real-World Example

Complete chatbot with memory:

```python
import anthropic
from HGR import MemoryEnhancedAgent

agent = MemoryEnhancedAgent()

def chatbot_loop():
    user_id = "user_001"
    
    system_base = """You are ALEX, a helpful assistant.
You remember users and provide personalized help.
You have access to complete conversation history and user facts."""

    print("💬 ALEX Chatbot (type 'quit' to exit)\n")
    
    while True:
        user_input = input("You: ").strip()
        if user_input.lower() in ['quit', 'exit']:
            break
        
        # 1. Get enriched prompt
        system = agent.get_enhanced_system_prompt(
            user_id, user_input, system_base
        )
        
        # 2. Get history
        messages = agent.get_chat_history(user_id) + [
            {"role": "user", "content": user_input}
        ]
        
        # 3. Call Claude
        client = anthropic.Anthropic()
        response = client.messages.create(
            model="claude-3-sonnet-20240229",
            max_tokens=1024,
            system=system,
            messages=messages
        )
        
        reply = response.content[0].text
        
        # 4. Save & learn
        agent.add_chat_message(user_id, "user", user_input)
        agent.add_chat_message(user_id, "assistant", reply)
        agent.extract_and_store_facts(user_id, user_input, reply)
        
        print(f"\nALEX: {reply}\n")

if __name__ == "__main__":
    chatbot_loop()
```

---

## ⚙️ Configuration

```python
from HGR import MemoryConfig, MemoryEnhancedAgent

config = MemoryConfig(
    db_path="my_memory.db",           # Where to store SQLite
    short_term_size=30,               # RAM cache size (short)
    medium_term_size=100,             # RAM cache size (medium)
    max_chat_history=200,             # Keep last N messages
    chat_history_to_llm=40,           # Send N messages to LLM
    max_facts_in_prompt=20,           # Max facts to inject
    cron_tick_interval=30,            # Cron check frequency (sec)
)

agent = MemoryEnhancedAgent(config)
```

---

## 🔐 Privacy & Data

- **Local storage**: Everything in SQLite by default
- **No external calls**: HGR is pure Python
- **GDPR compliant**: Easy data deletion
  ```python
  # Right to be forgotten
  agent.clear_chat_history(user_id)
  agent.facts.delete(user_id, delete_all=True)
  ```

---

## 🚨 Troubleshooting

**"Facts not being injected"**
```python
# Check if facts exist
facts = agent.get_user_facts(user_id)
if not facts:
    print("No facts yet. Extract with extract_and_store_facts()")

# Check relevance scoring
from HGR import RelevanceScorer
score = RelevanceScorer.jaccard("query text", "fact text")
print(f"Relevance score: {score}")  # Must be > 0.05
```

**"Database is locked"**
```python
# Already fixed with WAL mode, but can increase timeout:
agent.db.conn.execute("PRAGMA busy_timeout = 10000")
```

**"Memory keeps growing"**
```python
# Cleanup old facts by category
agent.facts.delete(user_id, category="temp")

# Or delete old steps
agent.db.execute(
    "DELETE FROM context_steps WHERE timestamp < ?",
    (time.time() - 30*24*3600,)  # 30 days ago
)
```

See **[HGR_ARCHITECTURE.md](./HGR_ARCHITECTURE.md#troubleshooting)** for more.

---

## 📊 Performance

Typical usage:
- **Add message**: ~2ms (SQLite insert)
- **Get history**: ~1ms (cache hit) / ~5ms (DB load)
- **Store fact**: ~3ms
- **Extract facts**: ~5ms (regex matching)
- **Build prompt**: ~2ms (cache + relevance scoring)

**Storage**:
- Per user per year: ~2-5 MB (depends on message volume)
- 1000 users, 1 year: ~10-50 MB total

---

## 🤝 Contributing

Issues and PRs welcome!

```bash
# Development
pip install pytest
pytest tests/

# Code style
black HGR.py
```

---

## 📄 License

MIT License - Free for commercial use.

---

## 🎓 Learn More

- **[Full Architecture Documentation](./HGR_ARCHITECTURE.md)** - Deep dive into design
- **[API Examples](./examples/)** - Code snippets
- **[Database Schema](./HGR_ARCHITECTURE.md#banco-de-dados)** - SQLite details

---

## 💡 Quick Tips

1. **Always enrich prompts** - Use `get_enhanced_system_prompt()`
2. **Extract facts early** - Call after each response
3. **Use importance levels** - Critical facts = 0.9+
4. **Monitor stats** - Check growth with `get_stats()`
5. **Backup your DB** - SQLite is a file, just copy it

---

## 🎯 What's Next?

- [x] Core memory system
- [x] Fact extraction
- [x] Context injection
- [x] Multi-user support
- [x] Cron scheduling
- [ ] Vector embeddings for similarity search
- [ ] Automatic summarization
- [ ] Multi-database support (PostgreSQL, etc)

---

**Built for cognitive systems engineering 🧠**

Made with ❤️ for agents that remember.
