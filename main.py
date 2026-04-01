import asyncio
import json
import os
from datetime import datetime, timezone
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel
from typing import Optional

app = FastAPI(title="OG DeFi Risk Dashboard")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Pydantic models ──────────────────────────────────────────────────────────

class ApproveRequest(BaseModel):
    private_key: str

class RiskRequest(BaseModel):
    private_key: str
    wallet_address: str
    collateral_asset: str
    collateral_amount: float
    borrow_asset: str
    borrow_amount: float
    collateral_price_usd: float

class VolatilityRequest(BaseModel):
    private_key: str
    asset: str
    price_history: list[float]

class AgentActionRequest(BaseModel):
    private_key: str
    action: str
    position_id: str
    amount: Optional[float] = None

# ── SDK helper ───────────────────────────────────────────────────────────────

def get_llm(private_key: str):
    try:
        import opengradient as og
        llm = og.LLM(private_key=private_key)
        return llm, og
    except ImportError:
        raise HTTPException(500, "opengradient not installed")
    except Exception as e:
        raise HTTPException(400, f"SDK init error: {e}")

# ── Health ───────────────────────────────────────────────────────────────────

@app.get("/api/health")
def health():
    return {"status": "ok", "timestamp": datetime.now(timezone.utc).isoformat()}

# ── OPG approval ─────────────────────────────────────────────────────────────

@app.post("/api/approve")
async def approve(req: ApproveRequest):
    llm, og = get_llm(req.private_key)
    try:
        approval = llm.ensure_opg_approval(opg_amount=10.0)
        return {
            "success": True,
            "allowance_before": str(approval.allowance_before),
            "allowance_after": str(approval.allowance_after),
            "tx_hash": approval.tx_hash,
        }
    except Exception as e:
        raise HTTPException(400, str(e))

# ── Risk assessment ──────────────────────────────────────────────────────────

@app.post("/api/risk/assess")
async def assess_risk(req: RiskRequest):
    llm, og = get_llm(req.private_key)
    col_val = req.collateral_amount * req.collateral_price_usd
    ltv = (req.borrow_amount / col_val * 100) if col_val > 0 else 0
    hf = (col_val / req.borrow_amount) if req.borrow_amount > 0 else 999

    prompt = f"""You are a DeFi risk engine. Analyze this position and respond ONLY with valid JSON (no markdown fences).

Collateral: {req.collateral_amount} {req.collateral_asset} (${col_val:,.2f} at ${req.collateral_price_usd})
Borrowed: {req.borrow_amount} {req.borrow_asset}
LTV: {ltv:.1f}%  Health Factor: {hf:.3f}  Wallet: {req.wallet_address}

Respond with ONLY this JSON:
{{"risk_score":0,"liquidation_probability_24h":0.0,"liquidation_probability_7d":0.0,"health_factor_assessment":"SAFE","recommended_collateral_ratio":1.5,"max_safe_borrow":0.0,"action":"HOLD","reasoning":"text","price_drop_to_liquidation_pct":0.0}}"""

    try:
        result = await llm.completion(
            model=og.TEE_LLM.GPT_4O,
            prompt=prompt,
            max_tokens=400,
            temperature=0.0,
        )
        raw = result.completion_output.strip().strip("```json").strip("```").strip()
        assessment = json.loads(raw)
        return {
            "success": True,
            "assessment": assessment,
            "position": {"collateral_value_usd": round(col_val, 2), "ltv_pct": round(ltv, 2), "health_factor": round(hf, 4)},
            "proof": {
                "payment_hash": result.payment_hash,
                "inference_mode": "TEE",
                "model": "gpt-4o",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "network": "OpenGradient / Base Sepolia",
            },
        }
    except json.JSONDecodeError:
        raise HTTPException(500, f"LLM returned non-JSON output")
    except Exception as e:
        raise HTTPException(500, str(e))

# ── Volatility forecast ──────────────────────────────────────────────────────

@app.post("/api/volatility/forecast")
async def forecast(req: VolatilityRequest):
    llm, og = get_llm(req.private_key)
    prices = ", ".join(f"{p:.2f}" for p in req.price_history[-24:])
    prompt = f"""You are a crypto volatility model. Analyze {req.asset} hourly prices and respond ONLY with valid JSON (no markdown).
Prices (oldest→newest): [{prices}]
Respond with ONLY: {{"predicted_volatility_1h":0.0,"predicted_volatility_24h":0.0,"trend":"SIDEWAYS","volatility_regime":"MEDIUM","expected_range_low":0.0,"expected_range_high":0.0,"confidence":0.0,"signal":"HOLD","rationale":"text"}}"""

    try:
        result = await llm.completion(model=og.TEE_LLM.GPT_4O, prompt=prompt, max_tokens=300, temperature=0.0)
        raw = result.completion_output.strip().strip("```json").strip("```").strip()
        forecast_data = json.loads(raw)
        return {
            "success": True,
            "asset": req.asset,
            "forecast": forecast_data,
            "proof": {"payment_hash": result.payment_hash, "inference_mode": "TEE", "timestamp": datetime.now(timezone.utc).isoformat()},
        }
    except json.JSONDecodeError:
        raise HTTPException(500, "LLM returned non-JSON output")
    except Exception as e:
        raise HTTPException(500, str(e))

# ── Agent action ─────────────────────────────────────────────────────────────

@app.post("/api/agent/act")
async def agent_act(req: AgentActionRequest):
    llm, og = get_llm(req.private_key)
    prompts = {
        "rebalance": f"DeFi agent: Position {req.position_id} needs rebalancing. Determine optimal strategy.",
        "add_collateral": f"DeFi agent: Position {req.position_id} health factor is low. Determine collateral to add (hint: {req.amount}).",
        "reduce_position": f"DeFi agent: Position {req.position_id} is over-leveraged. Determine debt reduction.",
    }
    prompt = f"""{prompts.get(req.action, 'Analyze this DeFi position.')}
Respond ONLY with JSON (no markdown): {{"action_taken":"text","amount_adjusted":0.0,"expected_health_factor_after":0.0,"gas_estimate_gwei":0,"priority":"MEDIUM","steps":["step1","step2","step3"],"estimated_savings_usd":0.0,"rationale":"text"}}"""

    try:
        result = await llm.completion(model=og.TEE_LLM.GPT_4O, prompt=prompt, max_tokens=400, temperature=0.1)
        raw = result.completion_output.strip().strip("```json").strip("```").strip()
        plan = json.loads(raw)
        return {
            "success": True,
            "position_id": req.position_id,
            "action": req.action,
            "plan": plan,
            "proof": {"payment_hash": result.payment_hash, "inference_mode": "TEE", "timestamp": datetime.now(timezone.utc).isoformat(), "verified": True},
        }
    except json.JSONDecodeError:
        raise HTTPException(500, "LLM returned non-JSON output")
    except Exception as e:
        raise HTTPException(500, str(e))

# ── Mock portfolio ────────────────────────────────────────────────────────────

@app.get("/api/portfolio/mock")
def mock_portfolio():
    return {
        "total_collateral_usd": 125400.00,
        "total_borrowed_usd": 62100.00,
        "net_apy": 4.72,
        "positions": [
            {"id": "pos-001", "protocol": "Aave v3", "collateral_asset": "ETH", "collateral_amount": 32.5, "collateral_price": 2847.20, "borrow_asset": "USDC", "borrow_amount": 45000, "health_factor": 2.051, "ltv_pct": 48.7, "status": "SAFE"},
            {"id": "pos-002", "protocol": "Compound v3", "collateral_asset": "wBTC", "collateral_amount": 0.85, "collateral_price": 68420.00, "borrow_asset": "DAI", "borrow_amount": 17100, "health_factor": 1.402, "ltv_pct": 66.1, "status": "WARNING"},
            {"id": "pos-003", "protocol": "MorphoBlue", "collateral_asset": "stETH", "collateral_amount": 8.2, "collateral_price": 2810.00, "borrow_asset": "USDT", "borrow_amount": 0, "health_factor": 999, "ltv_pct": 0, "status": "SAFE"},
        ],
        "price_history": {
            "ETH": [2680,2710,2695,2720,2755,2730,2760,2790,2810,2798,2820,2847,2835,2860,2845,2830,2855,2870,2848,2860,2875,2868,2847,2847],
            "wBTC": [67200,67450,67800,68100,67950,68200,68350,68420,68510,68380,68200,68300,68420,68500,68350,68420,68510,68420,68350,68420,68490,68420,68410,68420],
        },
    }

# ── Serve React/static frontend ──────────────────────────────────────────────
# Mount static assets (JS, CSS, etc.)
if os.path.exists("static"):
    app.mount("/static", StaticFiles(directory="static"), name="static")

# Catch-all: serve index.html for all non-API routes (SPA routing)
@app.get("/{full_path:path}")
async def serve_spa(full_path: str):
    index = "static/index.html"
    if os.path.exists(index):
        return FileResponse(index)
    return JSONResponse({"detail": "Frontend not found"}, status_code=404)
