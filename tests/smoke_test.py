"""End-to-end smoke test for the standalone HGR package."""

import asyncio
import tempfile
from pathlib import Path

from HGR import MemoryConfig, MemoryEnhancedAgent


async def run_smoke_test() -> None:
    """Validate the main public workflows against a temporary SQLite database."""
    with tempfile.TemporaryDirectory() as directory:
        database_path = Path(directory) / "hgr_smoke.db"
        config = MemoryConfig(db_path=str(database_path))
        user_id = "smoke_user"

        agent = MemoryEnhancedAgent(config)
        agent.add_chat_message(user_id, "user", "My name is Ana. Email: ana@example.com")
        agent.add_chat_message(user_id, "assistant", "Welcome, Ana.")

        created = agent.extract_and_store_facts(
            user_id,
            "My name is Ana. Email: ana@example.com",
            "Welcome, Ana.",
        )
        assert {"nome", "email"}.issubset(created), created
        assert agent.facts.get(user_id, "nome").value == "Ana"
        assert agent.facts.recall(user_id, category="auto_extracted")

        agent.record_step(
            user_id,
            "How should I structure my API?",
            {
                "thought": "Recommend a layered API structure.",
                "action": "final_answer",
                "confidence": 0.90,
                "result": "Provided a layered architecture recommendation.",
            },
        )

        # Create a second agent to prove that chat, facts, and important steps persist.
        restored = MemoryEnhancedAgent(config)
        history = restored.get_chat_history(user_id)
        assert len(history) == 2, history
        prompt = restored.get_enhanced_system_prompt(
            user_id,
            "An unrelated follow-up question",
            "You are a helpful assistant.",
        )
        assert "Ana" in prompt, prompt
        assert "layered API structure" in prompt, prompt

        async def executor(job):
            if job.task_type != "agent":
                raise ValueError("Only agent jobs are enabled in this test")
            return f"completed:{job.name}"

        restored.set_cron_executor(executor)
        job = restored.crons.create(
            user_id=user_id,
            name="Smoke job",
            description="Verify controlled cron execution",
            schedule="every:1h",
            task_type="agent",
            task="Run the smoke-test scheduled action.",
        )
        assert job.next_run is not None
        assert len(restored.crons.list_jobs(user_id, status="active")) == 1

        result = await restored.crons.run_now(job.id, user_id)
        assert result["status"] == "executed", result
        assert result["last_output"] == "completed:Smoke job", result
        assert restored.crons.get_logs(job.id)[0]["status"] == "success"

        paused = restored.crons.toggle(job.id, user_id)
        assert paused is not None and paused.status == "paused"
        resumed = restored.crons.toggle(job.id, user_id)
        assert resumed is not None and resumed.status == "active"


if __name__ == "__main__":
    asyncio.run(run_smoke_test())
    print("HGR smoke test passed.")
