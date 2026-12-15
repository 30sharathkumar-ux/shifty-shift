# ShiftShield — Demo Walkthrough, Architecture & Honest Limitations Guide

> **Status:** Synthetic demo data and sandbox/mock partner adapter (`MockPayoutProvider`). Live Paytm payouts, live gig-platform scraping, and external LLM/Sarvam speech keys are not enabled in this prototype.

## 1. Timed 4–5 Minute Hackathon Demo Script (Section 17)

1. **0:00–0:35 — Problem Introduction:**
   - Gig workers earn across multiple platforms and incur fuel, maintenance, and data costs, making gross payouts misleading when planning for rent or EMI.
2. **0:35–1:10 — Unified Income Dashboard (`Home` & `Income` tabs):**
   - Load **Ravi Kumar (Demo)** (`demo-ravi`, Delivery + Ride-hailing).
   - Show combined earnings from `QuickBite Delivery` and `CityRide Cabs`, recorded work costs separated from household costs, and **Net Work Earnings** explicitly labelled *"Net of recorded work costs"*.
   - Optional live proof: preview and commit `demo_data/ravi_quickbite_sample.csv` in `Income` tab, then re-preview to show SHA-256/reference deduplication prevents double-counting.
3. **1:10–1:55 — Income Shock Radar (`Home` tab):**
   - Point to Ravi's **Income Shock Radar** card showing recent daily earnings dropped >35% below his earlier active-day baseline while ₹5,200 in essential obligations (Rent + Two-wheeler EMI) are due within 14 days.
   - Switch briefly in `Profile` tab to **Meera Nair (Demo)** (`stable`) and **Arjun Verma (Demo)** (`insufficient_data`) to show data-sufficiency checks prevent false alerts.
4. **1:55–2:45 — What-If Simulator (`Plan` tab → `What-If Simulator`):**
   - Click **"Test This Drop in What-If Simulator"** from Ravi's shock card (or open `Plan`).
   - With `₹4,500` available cash and `₹3,000` baseline expected income against `₹5,200` essential bills and `₹1,000` reserve:
     - Baseline discretionary: **`₹1,300.00`**
     - After `35%` income drop (`₹1,950.00` scenario income): **`₹250.00`**
   - Open the calculation breakdown and point out every input carries its provenance label (`manual`, `user_entered`, `estimated`, `hypothetical`).
5. **2:45–3:25 — Multilingual Financial Copilot (`Ask AI` tab):**
   - Select `KN` (Kannada) and run the utterance:
     `"Nanna income kadime aagide. Ee tingalu rent pay madoke agutta?"`
   - Show the LangGraph supervisor invoking deterministic tools (`run_income_shock_analysis`, `calculate_safe_to_spend`) and returning grounded figures.
   - Optionally demonstrate `"I earned 900 from delivery today, spent 180 on petrol, and 70 on food"` to show extraction + **mandatory user confirmation** before saving.
6. **3:25–4:00 — ScamShield (`Ask AI` tab → `ScamShield Check`):**
   - Analyze `"URGENT: Your payout wallet is suspended. Pay ₹10 to unblock immediately at https://bit.ly/verify-wallet"`.
   - Show triggered risk indicators, safe steps, official reporting channels (`1930` / `cybercrime.gov.in`), and note that automated checks never guarantee a message is safe.
7. **4:00–4:30 — Paytm Sandbox Payout Adapter (`Profile` tab):**
   - Trigger `Simulate Payout` on `SIM-INC-RAIN-01` (`₹450.00 INR`).
   - Highlight explicit `mock_sandbox` badge, state transitions (`draft → awaiting_approval → initiated → success`), and explain live payouts require an authorised partner agreement and credentials.

---

## 2. Architecture & Competitive Positioning Slide Notes

- **Standalone Architecture:** React Native + TypeScript mobile app (`mobile/`) + FastAPI backend (`backend/`) + LangGraph supervisor + deterministic `Decimal` Python calculation engines + PostgreSQL/SQLite ledger + `PayoutProvider` adapter.
- **Safer Competitive Framing (Section 6.2):**
  *"ShiftShield differentiates itself by combining multi-source gig income records, work-cost-aware net earnings, income-shock monitoring, and explainable scenario planning in one worker-focused experience — without acting as a competing lender or wallet."*

---

## 3. Honest Limitations & Future Roadmap Slide Notes

### Current Prototype Limitations
1. **Synthetic Data & Manual/CSV Ingestion:** Uses synthetic demo profiles (`demo-ravi`, `demo-meera`, `demo-arjun`), manual entry, and CSV import; does not scrape Swiggy, Zomato, Uber, Ola, Paytm, or bank apps.
2. **Paytm Sandbox Adapter Only:** `PaytmPayoutProvider` is stubbed behind `PayoutProvider`; only `MockPayoutProvider` (`mock_sandbox`) runs without approved Paytm partner credentials.
3. **Fallback Copilot & Speech Modes:** Without `GEMINI_API_KEY`, `OPENAI_API_KEY`, or `SARVAM_API_KEY` configured, the LangGraph copilot uses deterministic intent/response formatting and voice accepts transcript input (`not_configured_transcript_fallback`).
4. **ScamShield Text-Only:** Screenshot OCR is not yet implemented in this MVP.

### Future Roadmap (Post-Hackathon)
- Authorised partner payout integrations (Paytm Payouts / platform APIs) with merchant/partner approval.
- Consent-based bank data access via regulated Account Aggregator / FIU partnerships.
- Live Sarvam AI regional STT/TTS and configurable LLM phrasing strictly grounded in deterministic tool results.
- Legal/compliance review for data protection, payment workflows, and grievance handling.
