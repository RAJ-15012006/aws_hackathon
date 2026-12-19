# FogGuard AI – Winter Hacks 2026 Demo Script (< 3 Minutes)

**Target Duration:** 2 minutes 40 seconds  
**Hackathon:** Winter Hacks 2026 (WeMakeDevs × AWS Builder Center)

---

## 0:00 – 0:30 | The Real-World Problem & Overview
- **Screen:** `Home / Overview` page (Dark Navy theme).
- **Narration:**
  > "During Indian winters, dense fog routinely delays long-distance trains by 30 to 120 minutes. Passengers with connecting trains have no clear way to know if their transfer is still safe—and generic chatbots often hallucinate train numbers or timings.
  > This is **FogGuard AI**: a Winter Travel Intelligence and Railway Connection Safety Platform powered by a deterministic Python risk engine, weather intelligence, and a 5-agent **AWS Strands Agents** architecture."
- **Highlight:** Point to the KPI cards and the honest status pills (showing Weather source, Strands mode, Storage mode, and no fabricated live rail feeds).

## 0:30 – 1:10 | Smart Journey Planner & Overnight Handling
- **Screen:** `Journey Planner` page.
- **Action:**
  1. Select `SCN-02: Overnight Fog Express (High Risk)` from the preset dropdown and click **Apply Selected Scenario**.
  2. Show how `23:45` arrival and `00:45` next-day departure are automatically calculated as a **60-minute overnight connection**, with a 20-minute transfer and 45-minute fog delay.
  3. Click **Calculate & Save to History (DynamoDB / Local)**.

## 1:10 – 1:50 | Deterministic Risk Engine & 5 AWS Strands Agents
- **Screen:** `Connection Risk Analysis` page.
- **Narration:**
  > "Instead of letting an LLM guess math, FogGuard AI computes every metric deterministically—showing the exact calculation breakdown table, risk gauge, and time budget bar chart.
  > Below, our 5 **AWS Strands Agents**—Journey Analysis, Delay Risk, Weather Intelligence, Alternative Planning, and Decision Support—execute real `@tool` functions and structured Pydantic outputs."
- **Action:** Click through `4. Alternative Planning Agent` and `5. Agent Execution Trace` tabs to prove real tool grounding and execution trace.

## 1:50 – 2:20 | Delay Simulator, Weather & AI Passenger Assistant
- **Screen:** `Delay Simulator` -> `AI Travel Assistant`.
- **Action:**
  1. On `Delay Simulator`, drag the custom delay slider and show the Plotly chart crossing the 0-minute missed-connection line.
  2. On `AI Travel Assistant`, click **"What happens if my first train is delayed by 30 minutes?"** and show the instant tool-verified calculation.

## 2:20 – 2:45 | AWS Cloud Readiness, Testing & Closing
- **Screen:** `Alerts and Journey History` -> terminal/README.
- **Narration:**
  > "On the Alerts & History page, FogGuard AI checks High/Critical risk, delay jumps, and fog visibility alerts—integrating with Amazon DynamoDB, Amazon SNS, Amazon EventBridge, and our deployable AWS Lambda handler (`aws_lambda_handler.py`), with transparent local fallback when offline. All 21 automated pytest checks pass."
