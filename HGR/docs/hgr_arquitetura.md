# 🧠 HGR (Hierarchical Grounded Reasoning) v4.0

## Sistema de Memória Cognitiva para Agentes de IA

Uma arquitetura de memória **persistente, hierárquica e inteligente** que permite agentes manter contexto completo entre sessões.

---

## 📋 Índice

1. [Visão Geral](#visão-geral)
2. [Arquitetura Técnica](#arquitetura-técnica)
3. [Componentes Principais](#componentes-principais)
4. [Banco de Dados](#banco-de-dados)
5. [Scoring de Relevância](#scoring-de-relevância)
6. [Como Usar](#como-usar)
7. [API Reference](#api-reference)
8. [Boas Práticas](#boas-práticas)
9. [Troubleshooting](#troubleshooting)

---

## Visão Geral

### O Problema

Agentes de IA tradicionais sofrem de **amnesia**: a cada novo request, perdem contexto sobre o utilizador.

### A Solução: HGR

HGR implementa uma **memória multinível** que:

- ✅ **Persiste** dados em SQLite
- ✅ **Aprende** automaticamente factos
- ✅ **Injeta contexto** em cada prompt
- ✅ **Escala** para milhares de utilizadores
- ✅ **Funciona** com qualquer LLM
- ✅ **Zero latência adicional**

---

## Arquitetura Técnica

### Estrutura em Camadas

```
┌─────────────────────────────────────────┐
│    LLM (Claude, GPT, Llama, etc)        │
├─────────────────────────────────────────┤
│  System Prompt + Chat History           │
│  + Facts Injected + Context Steps       │
├─────────────────────────────────────────┤
│   MemoryEnhancedAgent (Interface)       │
├─────────────────────────────────────────┤
│ HierarchicalMemoryManager (Orquestrador)│
│ ├─ ChatHistoryManager                   │
│ ├─ FactsManager                         │
│ ├─ ContextStepsManager                  │
│ └─ CronManager                          │
├─────────────────────────────────────────┤
│  HGRDatabase (SQLite with WAL)          │
├─────────────────────────────────────────┤
│    agent_memory.db (Persistente)        │
│  ├─ chat_log        (conversas)         │
│  ├─ facts           (conhecimento)      │
│  ├─ context_steps   (raciocínio)        │
│  ├─ cron_jobs       (agendamento)       │
│  └─ cron_log        (histórico)         │
└─────────────────────────────────────────┘
```

### Ciclo de Vida

```
1. STARTUP
   └─ Carrega histórico + facts em RAM

2. USER REQUEST
   ├─ get_enhanced_system_prompt()
   │  ├─ Factos relevantes
   │  └─ Context steps relevantes
   ├─ get_chat_history()
   └─ Envia ao LLM

3. BOT RESPONSE
   ├─ add_chat_message() [grava]
   ├─ extract_and_store_facts() [aprende]
   ├─ record_step() [raciocínio]
   └─ DB atualizado

4. PERSISTÊNCIA
   └─ Tudo sobrevive reinícios
```

---

## Componentes Principais

### 1. ChatHistoryManager

**Responsabilidade**: Manter histórico persistente.

```python
# Armazenamento em 3 níveis:
├─ RAM Cache Curto (30 msgs, 1h)
├─ RAM Cache Médio (100 msgs, 24h)
└─ SQLite (200 msgs, infinito)

# Operações:
├─ add(user_id, role, content)     # Grava + cache
├─ get(user_id, last_n=40)         # Para LLM
└─ clear(user_id)                  # Limpa tudo
```

**Características**:
- Cada mensagem é guardada em SQLite imediatamente
- Auto-prune do histórico (keep last N)
- Recuperação automática pós-restart

### 2. FactsManager

**Responsabilidade**: Aprender e armazenar conhecimento.

```python
# Estrutura de Facto:
Fact(
    key="user_name",           # Identificador único
    value="Carlos",            # Conteúdo
    importance=0.95,           # 0.0-1.0 (prioridade)
    category="auto_extracted", # Tipo de facto
    tags=["verified"],         # Metadados
    access_count=5,            # Frequência
    last_accessed=1234567890,  # Recência
    created_at=1234567890      # Quando criado
)

# Operações:
├─ store(user_id, key, value, importance, category)
├─ extract_from_exchange(user_msg, bot_reply)  # Auto!
├─ get_all(user_id)
├─ search(user_id, term)
└─ delete(user_id, key)
```

**Extração Automática**:
HGR vem com padrões regex para extrair automaticamente:
- Nomes (português e inglês)
- Linguagens de programação
- Projetos em desenvolvimento
- Localização
- Email
- Profissão

Exemplo:
```
User: "Sou Carlos, trabalho com Python em Lisboa"
↓
Factos extraídos automaticamente:
├─ nome = "Carlos" (importance: 0.95)
├─ linguagem_preferida = "Python" (0.8)
└─ localizacao = "Lisboa" (0.7)
```

### 3. ContextStepsManager

**Responsabilidade**: Registar reasoning do agente.

```python
# Estrutura de Step:
ContextStep(
    query="Como instalar requests?",
    thought="Utilizador quer pip install",
    action="code_execution",
    confidence=0.95,
    importance=0.85,           # Auto-calculado
    tool_used="bash_tool",
    tool_result="Success",
    timestamp=1234567890
)

# Operações:
├─ store(user_id, step)
└─ format_for_prompt(user_id, query)  # Relevância
```

**Injeção Automática**:
Steps relevantes (por scoring) são injetados no prompt para o LLM ter contexto de raciocínios anteriores.

### 4. CronManager

**Responsabilidade**: Agendar tarefas periódicas.

```python
# Tipos de Schedule:
├─ "every:5m"           # A cada 5 minutos
├─ "every:1h"           # A cada hora
└─ "cron:0 8 * * *"    # Cron padrão

# Tipos de Tarefa:
├─ "agent"              # Prompt para LLM
├─ "shell"              # Comando bash
├─ "http"               # GET/POST
└─ "webhook"            # Custom callback

# Operações:
├─ create(user_id, name, schedule, task_type, task)
├─ run_now(job_id, user_id)
├─ pause(job_id, user_id)
└─ resume(job_id, user_id)
```

---

## Banco de Dados

### Schema: chat_log

```sql
CREATE TABLE chat_log (
    id         INTEGER PRIMARY KEY,
    user_id    TEXT NOT NULL,      -- Isolamento por user
    role       TEXT NOT NULL,      -- "user" ou "assistant"
    content    TEXT NOT NULL,      -- Mensagem (até 10MB)
    timestamp  REAL NOT NULL,      -- Unix timestamp
    session_id TEXT DEFAULT ''     -- ID diária
)
-- Índice: (user_id, timestamp DESC)
-- Limite: 200 msgs/user
-- TTL: Infinito
```

### Schema: facts

```sql
CREATE TABLE facts (
    id            INTEGER PRIMARY KEY,
    user_id       TEXT NOT NULL,
    key           TEXT NOT NULL,       -- "user_name", "preferred_lang"
    value         TEXT NOT NULL,       -- "Carlos", "Python"
    importance    REAL DEFAULT 0.5,    -- 0.0-1.0
    category      TEXT DEFAULT 'general',
    tags          TEXT DEFAULT '[]',   -- JSON array
    access_count  INTEGER DEFAULT 0,   -- Para scoring
    last_accessed REAL DEFAULT now,    -- Para scoring
    created_at    REAL DEFAULT now,
    UNIQUE(user_id, key)
)
-- Índices: (user_id), (user_id, importance DESC)
-- Limite: Sem limite
-- TTL: Infinito
```

### Schema: context_steps

```sql
CREATE TABLE context_steps (
    id          INTEGER PRIMARY KEY,
    user_id     TEXT NOT NULL,
    session_id  TEXT DEFAULT '',
    query       TEXT NOT NULL,
    thought     TEXT NOT NULL,
    action      TEXT DEFAULT '',
    confidence  REAL DEFAULT 0.8,
    importance  REAL DEFAULT 0.3,      -- Auto-calculado
    tool_used   TEXT DEFAULT '',
    tool_result TEXT DEFAULT '',       -- Truncado 300 chars
    keywords    TEXT DEFAULT '',
    timestamp   REAL NOT NULL
)
-- Índice: (user_id, importance DESC)
-- Limite: Sem limite explícito
-- TTL: Persistente
```

### Schema: cron_jobs

```sql
CREATE TABLE cron_jobs (
    id          INTEGER PRIMARY KEY,
    user_id     TEXT NOT NULL,
    name        TEXT NOT NULL,
    description TEXT DEFAULT '',
    schedule    TEXT NOT NULL,         -- "every:5m" ou "cron:..."
    task_type   TEXT NOT NULL,         -- "agent", "shell", "http"
    task        TEXT NOT NULL,         -- Prompt ou comando
    status      TEXT DEFAULT 'active',
    last_run    REAL,
    next_run    REAL,                  -- Calculado dinamicamente
    run_count   INTEGER DEFAULT 0,
    last_output TEXT DEFAULT '',
    last_error  TEXT DEFAULT '',
    created_at  REAL DEFAULT now
)
```

### Otimizações SQLite

```python
PRAGMA journal_mode=WAL      # Write-Ahead Logging
PRAGMA foreign_keys=ON       # Integridade referencial
PRAGMA synchronous=NORMAL    # Balanço perf/segurança
```

**WAL (Write-Ahead Logging)**:
- Readers não bloqueiam writers
- Writers não bloqueiam readers
- Ideal para aplicações concorrentes

---

## Scoring de Relevância

### Problema

Com centenas de factos, não podemos injetar tudo. Precisamos de priorizar.

### Solução: 4 Métricas

#### 1. Jaccard Similarity (Lexical Match)

```python
def jaccard(a: str, b: str) -> float:
    ka = keywords(a)  # Remove stop words
    kb = keywords(b)
    inter = len(ka & kb)
    union = len(ka | kb)
    return inter / union

# Exemplo:
query = "Como instalar Python?"
fact = "Python"
score = jaccard(query, fact)  # ~0.25
```

#### 2. Importance Boost

```python
def importance(thought: str, confidence: float, has_result: bool) -> float:
    boosts = {'erro', 'error', 'bug', 'fix', 'crítico', 'importante'}
    boost = sum(0.08 for w in boosts if w in thought.lower())
    return min(1.0, confidence + boost + (0.15 if has_result else 0.0))

# Exemplo:
thought = "ERRO CRÍTICO no algoritmo"
importance(thought, 0.95, True)  # ~1.0
```

#### 3. Temporal Boost (Recência)

```python
def temporal_boost(last_accessed: float) -> float:
    age_hours = (time.time() - last_accessed) / 3600
    if age_hours < 1:      return 0.2
    if age_hours < 24:     return 0.1
    if age_hours < 168:    return 0.05
    return 0.0
```

#### 4. Frequency Boost (Acesso)

```python
def frequency_boost(access_count: int) -> float:
    if access_count > 50:  return 0.2
    if access_count > 20:  return 0.1
    if access_count > 5:   return 0.05
    return 0.0
```

#### Score Final

```python
final_score = (
    jaccard_sim * 0.5          # 50% relevância lexical
    + importance * 0.25        # 25% importância
    + temporal_boost * 0.15    # 15% recência
    + frequency_boost * 0.1    # 10% frequência
)

# Threshold: 0.05-0.95 (dinamicamente ajustado)
```

---

## Como Usar

### Setup Básico

```python
from HGR import MemoryEnhancedAgent, MemoryConfig

# Config (opcional - tem defaults)
config = MemoryConfig(
    db_path="agent_memory.db",
    short_term_size=30,
    max_chat_history=200,
    chat_history_to_llm=40,
    max_facts_in_prompt=20,
)

# Inicializar
agent = MemoryEnhancedAgent(config)
user_id = "user_123"
```

### Ciclo Completo

```python
# 1. Enriquecer prompt
base = "Tu és um assistente inteligente."
enhanced = agent.get_enhanced_system_prompt(user_id, query, base)
# enhanced = base + factos + steps relevantes

# 2. Obter histórico
history = agent.get_chat_history(user_id, last_n=40)
# history = [{"role": "user", "content": "..."}, ...]

# 3. Processar com LLM
response = llm.create(system=enhanced, messages=history + [user_msg])

# 4. Guardar conversa
agent.add_chat_message(user_id, "user", user_msg)
agent.add_chat_message(user_id, "assistant", response)

# 5. Extrair factos (CRÍTICO)
agent.extract_and_store_facts(user_id, user_msg, response)
# Bot aprende automaticamente!

# 6. Registar step (opcional)
agent.record_step(user_id, user_msg, {
    'thought': '...',
    'confidence': 0.95,
    'tool': 'bash_tool',
    'result': '...'
})

# 7. Stats (opcional)
stats = agent.get_stats(user_id)
```

---

## API Reference

### Chat History

```python
agent.add_chat_message(user_id, "user"|"assistant", content)
agent.get_chat_history(user_id, last_n=40) -> List[dict]
agent.clear_chat_history(user_id) -> int
```

### System Prompt (O Coração!)

```python
enriched = agent.get_enhanced_system_prompt(user_id, query, base_prompt)
# Retorna: base_prompt + factos relevantes + steps relevantes
```

### Facts

```python
agent.store_fact(user_id, key, value, importance=0.5, category="general")
agent.get_user_facts(user_id) -> Dict[str, Fact]
agent.extract_and_store_facts(user_id, user_msg, bot_reply) -> List[str]
agent.facts.search(user_id, term) -> List[Dict]
agent.facts.delete(user_id, key=None|category=None|delete_all=False)
```

### Context Steps

```python
agent.record_step(user_id, query, {
    'thought': str,
    'confidence': float,
    'action': str,
    'tool': str,
    'result': str
})
```

### Statistics

```python
agent.get_stats(user_id) -> dict
# {
#   "chat_history_count": int,
#   "facts": {"total": int, "by_category": {...}},
#   "context_steps": int,
#   "cron_jobs": int
# }
```

### Scheduled Tasks

```python
# Setup
async def executor(job):
    if job.task_type == "agent":
        return await call_llm(job.task)
    elif job.task_type == "shell":
        return subprocess.run(job.task, shell=True).stdout
    return "?"

agent.set_cron_executor(executor)

# Criar
job = agent.crons.create(user_id, name, description, schedule, task_type, task)

# Executar
result = await agent.crons.run_now(job.id, user_id)

# Controlar
agent.crons.pause(job.id, user_id)
agent.crons.resume(job.id, user_id)

# Scheduler
await agent.start_cron_scheduler()  # Roda forever
```

---

## Boas Práticas

### 1. Always Enrich Prompts

```python
# ❌ Errado
system = "Tu és um assistente"
# Bot não sabe nada sobre o utilizador

# ✅ Correto
system = agent.get_enhanced_system_prompt(uid, query, base)
# Bot tem contexto completo!
```

### 2. Extract Facts After Each Response

```python
# Sempre depois de resposta
agent.add_chat_message(uid, "assistant", response)
agent.extract_and_store_facts(uid, user_msg, response)
# Bot aprende continuamente
```

### 3. Use Importance Wisely

```python
# Critical facts
agent.store_fact(uid, "emergency_contact", "+351 912345678", importance=0.99)

# Nice-to-have
agent.store_fact(uid, "favorite_color", "blue", importance=0.3)

# Auto-extracted
agent.extract_and_store_facts(...)  # 0.5-0.8 automático
```

### 4. Monitor Stats

```python
stats = agent.get_stats(uid)
if stats["chat_history_count"] > 500:
    logger.warning(f"Large history for {uid}")
if stats["facts"]["total"] > 200:
    logger.warning(f"Many facts for {uid}")
```

### 5. Cleanup Regularly

```python
# Se dados crescerem muito
agent.clear_chat_history(uid)
agent.facts.delete(uid, delete_all=True)

# Ou use limits na config
```

---

## Troubleshooting

### Database is locked

```
sqlite3.OperationalError: database is locked
```

**Causa**: Múltiplas processes escrevendo simultaneamente.

**Solução**:
```python
agent.db.conn.execute("PRAGMA busy_timeout = 10000")
```

### Facts not being injected

```python
# 1. Existem factos?
facts = agent.get_user_facts(uid)
print(facts)  # Deve ter algo

# 2. São relevantes?
from HGR import RelevanceScorer
score = RelevanceScorer.jaccard(query, fact)
print(f"Score: {score}")  # Deve ser > 0.05
```

### Memory keeps growing

```python
# Cleanup por categoria
agent.facts.delete(uid, category="temp")

# Ou delete antigos steps
agent.db.execute(
    "DELETE FROM context_steps WHERE timestamp < ?",
    (time.time() - 30*24*3600,)  # 30 dias
)
```

### Cron não executa

```python
# 1. Executor foi setado?
agent.set_cron_executor(my_executor)

# 2. Scheduler iniciado?
await agent.start_cron_scheduler()

# 3. Job ativo?
jobs = agent.crons.get_by_user(uid)
print(jobs[0].status)  # Deve ser "active"
```

---

## FAQ

**P: Quanto espaço ocupa?**
R: 10-50MB para 1000 users com histórico completo.

**P: É GDPR-compliant?**
R: Sim, dados locais. Para GDPR:
```python
agent.clear_chat_history(uid)
agent.facts.delete(uid, delete_all=True)
agent.db.execute("DELETE FROM context_steps WHERE user_id=?", (uid,))
```

**P: Múltiplos bots no mesmo DB?**
R: Sim! Use diferentes `user_id`. SQLite com WAL suporta concorrência.

**P: E se reiniciar?**
R: Nada se perde - tudo em SQLite.
```python
agent = MemoryEnhancedAgent()  # Auto-load
```

**P: Posso fazer backup?**
R: Sim, é um arquivo:
```bash
cp agent_memory.db agent_memory.backup.db
```

---

## Conclusão

HGR transforma agentes amnésicos em assistentes inteligentes que:

- ✅ Lembram utilizadores
- ✅ Aprendem continuamente
- ✅ Personalizam respostas
- ✅ Nunca perdem contexto
- ✅ Operam offline

**Pronto para construir agentes cognitivos? 🚀**

---

**HGR v4.0** | MIT License | Engineered for Cognitive Systems 🧠
