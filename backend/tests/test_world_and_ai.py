"""Integration tests for /api/v1/world and /api/v1/ai endpoints."""

import pytest
from httpx import ASGITransport, AsyncClient

from app.database.base import Base
from app.database.connection import engine
from app.main import app

BASE_URL = "http://testserver"


async def _reset_schema():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)


@pytest.mark.asyncio
async def test_world_bootstrap_save_claim_vault_and_reset():
    await _reset_schema()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url=BASE_URL) as client:
        # 1. Bootstrap default demo user 1
        resp = await client.get("/api/v1/world/state")
        assert resp.status_code == 200, resp.text
        bundle = resp.json()
        assert bundle["userId"] == 1
        assert bundle["state"]["flexTokens"] == 240
        assert len(bundle["state"]["transactions"]) == 9
        assert len(bundle["dna"]["traits"]) == 4

        # 2. Save state update (mark a Dining transaction reviewed + switch to lock mode)
        state = bundle["state"]
        state["flexiFiMode"] = "lock"
        for tx in state["transactions"]:
            if tx["category"] == "Dining & Delivery":
                tx["reviewed"] = True
        save_resp = await client.put("/api/v1/world/state", json={"state": state})
        assert save_resp.status_code == 200, save_resp.text
        assert save_resp.json()["state"]["flexiFiMode"] == "lock"

        # 3. Claim boss mission hm-1 in lock mode (base 80 * 2.0 = 160 tokens)
        claim_resp = await client.post("/api/v1/world/boss-missions/hunger-monster/hm-1/claim")
        assert claim_resp.status_code == 200, claim_resp.text
        claimed = claim_resp.json()
        assert claimed["earnedTokens"] == 160
        assert claimed["state"]["flexTokens"] == 400
        hunger = next(b for b in claimed["state"]["bosses"] if b["id"] == "hunger-monster")
        assert hunger["currentHp"] == 80

        # 4. Duplicate claim returns 409
        dup_resp = await client.post("/api/v1/world/boss-missions/hunger-monster/hm-1/claim")
        assert dup_resp.status_code == 409

        # 5. Claim side quest dq-review (base 45 * 2.0 = 90 tokens)
        sq_resp = await client.post("/api/v1/world/side-quests/dq-review/claim")
        assert sq_resp.status_code == 200, sq_resp.text
        assert sq_resp.json()["earnedTokens"] == 90
        assert sq_resp.json()["state"]["flexTokens"] == 490

        # 6. Unlock vault item v-visor (cost 120)
        vault_resp = await client.post("/api/v1/world/vault/v-visor/unlock")
        assert vault_resp.status_code == 200, vault_resp.text
        assert vault_resp.json()["state"]["flexTokens"] == 370
        visor = next(v for v in vault_resp.json()["state"]["vaultItems"] if v["id"] == "v-visor")
        assert visor["unlocked"] is True

        # 7. Verify TokenLedger recorded all entries in SQLite
        ledger_resp = await client.get("/api/v1/world/ledger")
        assert ledger_resp.status_code == 200
        ledger = ledger_resp.json()
        assert len(ledger) >= 5
        assert any(e["transaction_type"] == "SPEND" and e["amount"] == 120 for e in ledger)

        # 8. Reset demo restores 240 tokens and clean state
        reset_resp = await client.post("/api/v1/world/reset")
        assert reset_resp.status_code == 200
        assert reset_resp.json()["state"]["flexTokens"] == 240
        assert reset_resp.json()["state"]["flexiFiMode"] == "balanced"


@pytest.mark.asyncio
async def test_ai_endpoints_insights_dna_simulation_and_coach():
    await _reset_schema()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url=BASE_URL) as client:
        insights_resp = await client.get("/api/v1/ai/insights")
        assert insights_resp.status_code == 200, insights_resp.text
        insights_data = insights_resp.json()
        assert insights_data["mode"] == "balanced"
        assert len(insights_data["availableModes"]) == 4

        dna_resp = await client.post("/api/v1/ai/financial-dna", json={})
        assert dna_resp.status_code == 200, dna_resp.text
        dna = dna_resp.json()
        assert "archetype" in dna
        assert len(dna["traits"]) == 4

        sim_resp = await client.post(
            "/api/v1/ai/simulate-decision",
            json={
                "title": "Studio Headphones",
                "amount": 2200,
                "category": "Shopping & Gear",
            },
        )
        assert sim_resp.status_code == 200, sim_resp.text
        sim = sim_resp.json()
        assert sim["buyNow"]["exceedsBudget"] is True
        assert sim["wait7Days"]["coolingOffDays"] == 7
        assert sim["saveTowardsGoal"]["newSavedTotal"] == 9000

        coach_resp = await client.post(
            "/api/v1/ai/coach",
            json={"question": "How should I tackle Hunger Monster?"},
        )
        assert coach_resp.status_code == 200, coach_resp.text
        coach = coach_resp.json()
        assert coach["advice"]
        assert coach["source"] in ("deterministic-ai", "gemini+deterministic")


@pytest.mark.asyncio
async def test_spa_root_served_when_built():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url=BASE_URL) as client:
        resp = await client.get("/")
    assert resp.status_code == 200
    assert "AuraRupee" in resp.text
