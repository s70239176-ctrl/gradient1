# OG DeFi Risk Dashboard

AI-powered DeFi risk management dApp built on **OpenGradient SDK** with full wallet connect (MetaMask, WalletConnect, Coinbase, Rainbow, and 300+ more wallets via Reown AppKit).

## Stack

| Layer | Tech |
|---|---|
| Backend | FastAPI + OpenGradient SDK |
| Wallet Connect | Reown AppKit v1.7 (WalletConnect v2) |
| Frontend | Vanilla HTML/JS (served by FastAPI) |
| Deploy | Railway (Docker) |
| Inference | OpenGradient TEE · GPT-4o · Base Sepolia |

## Deploy to Railway in 3 steps

### 1. Push to GitHub
```bash
git init
git add .
git commit -m "OG DeFi Risk Dashboard"
git remote add origin https://github.com/YOUR_USER/og-defi-dashboard.git
git push -u origin main
```

### 2. Deploy on Railway
1. Go to [railway.app](https://railway.app) → New Project → Deploy from GitHub repo
2. Select your repo — Railway auto-detects the `Dockerfile`
3. Add environment variables (optional, for production):
   - `PORT` is injected automatically by Railway
4. Click **Deploy** — live in ~60 seconds

Your app will get a public URL like `https://og-defi-dashboard.up.railway.app`

### 3. Update your WalletConnect Project ID
In `static/index.html`, replace the demo `projectId` with your own from [cloud.reown.com](https://cloud.reown.com):
```js
const projectId = 'YOUR_PROJECT_ID_FROM_CLOUD_REOWN_COM'
```
Then add your Railway URL to the allowed domains in the Reown Cloud dashboard.

## Run locally

```bash
pip install -r requirements.txt
uvicorn main:app --reload
# open http://localhost:8000
```

## Wallet Connect

Users can connect with **any** EVM wallet:
- MetaMask (browser extension)
- WalletConnect (QR code → mobile wallet)
- Coinbase Wallet
- Rainbow
- Trust Wallet
- Safe (Gnosis Safe)
- 300+ more via WalletConnect protocol

Once connected, the wallet address is auto-populated in all inference forms.

## Architecture

```
Browser (index.html)
  ├── Reown AppKit → wallet connection (MetaMask, WalletConnect, Coinbase…)
  └── REST API calls → FastAPI (main.py)
                            └── opengradient SDK
                                    └── TEE inference on Base Sepolia
                                            └── GPT-4o (verifiable)
                                                    └── payment_hash (on-chain proof)
```

## API Endpoints

| Method | Path | Description |
|---|---|---|
| GET | `/api/health` | Health check |
| POST | `/api/approve` | Approve $OPG Permit2 |
| POST | `/api/risk/assess` | Credit risk + liquidation prediction |
| POST | `/api/volatility/forecast` | Volatility forecast |
| POST | `/api/agent/act` | Agentic rebalancing plan |
| GET | `/api/portfolio/mock` | Mock portfolio data |
| GET | `/*` | Serves frontend (index.html) |
