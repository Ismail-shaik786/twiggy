# Deploy Twiggy + Genie with No Credit Card

This repository includes an all-in-one root [`Dockerfile`](../Dockerfile) that runs **Nginx + React Frontend + Flask API + Remote MCP Server + Genie AI Agent** inside **one single container** (~200–240 MB RAM) with zero credit card required.

Pair it with a free **Neon** PostgreSQL database (no credit card, no 30-day expiration).

---

## Step 1: Create a Free Neon PostgreSQL Database (No Card)

1. Sign up at [Neon](https://neon.tech/) using your GitHub account (no credit card required).
2. Create a new project (e.g., `twiggy`).
3. Copy the **Connection String** (looks like `postgresql://user:pass@ep-xxx.neon.tech/neondb?sslmode=require`).

---

## Option A: Render Free (Easiest — Direct from GitHub, No Card)

1. Sign up at [Render](https://render.com/) using your GitHub account (no credit card required).
2. Click **New → Blueprint** and select `Ismail-shaik786/twiggy`.
   - Render detects [`render.yaml`](../render.yaml) automatically and auto-generates `SECRET_KEY` and `JWT_SECRET_KEY`.
3. When prompted, paste:
   - `DATABASE_URL`: your Neon PostgreSQL connection string
   - `GEMINI_API_KEY`: a freshly rotated key from [Google AI Studio](https://aistudio.google.com/) *(optional — if blank, set `LLM_PROVIDER=deterministic`)*
4. Click **Apply**. First build takes ~4–6 minutes; Render runs migrations, seeds 120 restaurants & 3,000 dishes, and gives you a live HTTPS URL:
   - App: `https://<your-app>.onrender.com`
   - Genie status: `https://<your-app>.onrender.com/api/genie/status`
   - Remote MCP: `https://<your-app>.onrender.com/mcp`

> **Sleep note:** Render Free spins down after **15 minutes of inactivity** and takes ~40–60 seconds to wake up on the next visit.

---

## Option B: Hugging Face Spaces (2 vCPU / 16 GB RAM, No Card, Sleeps After 48h)

1. Sign up at [Hugging Face](https://huggingface.co/) (no credit card required).
2. Click **New Space**:
   - Name: `twiggy`
   - Visibility: **Public** (free tier)
   - SDK: **Docker → Blank**
3. Clone the new Space repo and copy this repository's files into it (excluding `.env` and `*.db`), then prepend this YAML header to the Space's `README.md`:
   ```yaml
   ---
   title: Twiggy Genie
   sdk: docker
   app_port: 7860
   ---
   ```
4. In Space **Settings → Variables and secrets**, add:
   - **Secrets:** `DATABASE_URL` (Neon URL), `SECRET_KEY`, `JWT_SECRET_KEY`, `GEMINI_API_KEY` (optional)
   - **Variables:** `LLM_PROVIDER=gemini`, `LLM_MODEL=gemini-3.5-flash-lite`, `ENFORCE_OPERATING_HOURS=false`
5. Push to the Space repo — it builds and serves live at `https://<your-hf-username>-twiggy.hf.space` (and `/mcp` for Remote MCP).

> **Sleep note:** Free CPU Spaces sleep after **48 hours of zero traffic** and keep data safely in Neon Postgres.

---

## Security Reminder
- Rotate any Gemini API key previously pasted in chat before deploying publicly.
- If you leave `GEMINI_API_KEY` empty on either host, set `LLM_PROVIDER=deterministic` so Genie still works for free without an external API key.
