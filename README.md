# FogGuard AI – Winter Travel Intelligence & Railway Connection Safety Platform

**Made by Raj · Built for Winter Hacks 2026 (WeMakeDevs × AWS Builder Center)**

FogGuard AI is a data-driven winter travel safety platform that helps railway passengers evaluate train-to-train connection risks during winter fog disruptions, simulate incoming delays, monitor hub visibility, and receive grounded recommendations powered by **AWS Strands Agents** and **AWS Cloud Services**.

---

## 1. Problem Statement

Every winter, dense fog and poor visibility disrupt railway schedules across major corridors. Passengers taking connecting trains—students, families, and long-distance travellers—often miss their onward train because they lack:

- Clear, mathematically transparent connection risk estimates.
- Accurate remaining transfer time after incoming delays and platform walk duration.
- Visibility into how incremental fog delays (15, 30, 45, 60+ min) break a connection.
- Grounded, non-hallucinated contingency planning.
- Timely high-risk alerts before reaching the interchange station.

---

## 2. Project Objectives

1. **Deterministic Risk First**: Calculate connection feasibility, remaining transfer time, net safety margin, and a 0–100 risk score using transparent Python formulas—never arbitrary LLM guesswork.
2. **Real Agentic Orchestration**: Coordinate 5 specialized **AWS Strands Agents** (`strands-agents`) equipped with real `@tool` functions and Pydantic structured outputs.
3. **Honest Data Integrity**: Never fabricate live train running statuses, platform assignments, or live weather observations. Clearly label Simulation Mode vs Live API / AWS connections.
4. **Accessible Passenger UX**: Deliver an intuitive 8-page Streamlit + Plotly interface with Dark Navy and Light mode options.

---

## 3. Key Features

- **Smart Journey Planner**: Supports single and multi-connection itineraries, strict input validation (`HH:MM`), automatic overnight & explicit multi-day offsets (`+0/+1/+2 days`), passenger mobility profiles (`Solo`, `Family / Heavy Luggage +10m`, `Senior / Wheelchair +15m`), and curated winter corridor presets (`data/sample_journeys.csv`).
- **Deterministic Connection Risk Engine**: Classifies journeys into `LOW RISK`, `MEDIUM RISK`, `HIGH RISK`, or `CRITICAL RISK` with a full step-by-step calculation breakdown table.
- **Dual-Station Fog & Weather Intelligence**: Retrieves live temperature, humidity, visibility (meters), and observation timestamps for both **origin** and **interchange hub** stations via OpenWeatherMap (`OPENWEATHER_API_KEY`), detects stale data (`> 30 min`), suggests an advisory fog stress-test, and offers a clearly labelled Simulation Mode when unconfigured.
- **5-Agent AWS Strands Pipeline**:
  1. `JourneyAnalysisAgent` — validates schedule structure and overnight crossovers.
  2. `DelayRiskAgent` — interprets deterministic risk margins and delay break-even thresholds.
  3. `WeatherIntelligenceAgent` — evaluates fog/visibility hazards and observation freshness.
  4. `AlternativePlanningAgent` — proposes strictly grounded contingency actions without inventing trains.
  5. `DecisionSupportAgent` — synthesizes specialist findings into an actionable verdict.
- **Intelligent Passenger Assistant**: Conversational Q&A grounded in active journey context and live what-if delay simulation (`simulate_what_if_delay_tool`).
- **Delay Scenario Simulator**: Compares 0, 15, 30, 45, 60 min + custom delay scenarios with interactive Plotly dual-axis comparison charts.
- **Passenger Alerts & Journey History**: Evaluates High/Critical risk, delay jump (`>= 15 min`), and fog alerts; dispatches via **Amazon SNS** / **Amazon EventBridge** when configured or logs clearly labelled simulated local alerts; persists history to **Amazon DynamoDB** with automatic **SQLite** fallback.

---

## 3A. Screenshots

### Home / Overview (1-Click Scenarios, Route Track & 3-Step Guide)
![Home Overview](screenshots/home_overview.png)

### Connection Risk Analysis & AWS Strands Multi-Agent View
![Connection Risk Analysis](screenshots/connection_risk_analysis.png)

### Delay Scenario Simulator (0–60m + Custom & Fog Stress-Test)
![Delay Simulator](screenshots/delay_simulator.png)

---

## 4. System Architecture

```mermaid
flowchart TD
    U[Passenger / Streamlit UI] --> JP[Smart Journey Planner & Validators]
    JP --> RE[Deterministic Risk Engine]
    U --> WS[Weather Service: OpenWeatherMap or Simulation]
    RE --> SA[AWS Strands 5-Agent Pipeline]
    WS --> SA
    SA -->|BedrockModel when configured| BR[Amazon Bedrock]
    SA -->|Fallback when unconfigured| TG[Strands @tool Grounded Mode]
    RE --> NS[Alert & Notification Service]
    WS --> NS
    NS --> SNS[Amazon SNS / Local Alert Log]
    NS --> EB[Amazon EventBridge]
    EB --> LMB[AWS Lambda Monitor Handler]
    JP --> DDB[Amazon DynamoDB / Local SQLite Fallback]
```

---

## 5. AWS Integration

| AWS Service | Role in FogGuard AI | Fallback When Unconfigured |
|---|---|---|
| **AWS Strands Agents (`strands-agents`)** | Multi-agent orchestration with `@tool` execution & Pydantic structured outputs | Runs the exact same `@tool` pipeline deterministically |
| **Amazon Bedrock (`BedrockModel`)** | LLM reasoning & conversational synthesis (`BEDROCK_MODEL_ID`) | `STRANDS_TOOL_GROUNDED_FALLBACK` (clearly labelled) |
| **Amazon DynamoDB** | Persists saved journeys (`FogGuardJourneys`) & alerts (`FogGuardAlerts`) | Local SQLite (`data/fogguard_local.db`) |
| **Amazon SNS** | Publishes High/Critical/Fog passenger alerts (`SNS_TOPIC_ARN`) | `SIMULATED_LOCAL_ALERT` log |
| **Amazon EventBridge & AWS Lambda** | Scheduled connection risk monitoring (`services/aws_lambda_handler.py`) | Local trigger evaluation |

---

## 6. Project Structure

```text
FogGuard-AI/
├── app.py                        # 8-page Streamlit application
├── config.py                     # Central config & transparent thresholds
├── requirements.txt              # Python dependencies
├── .env.example                  # Environment variable template (no secrets)
├── .gitignore
├── agents/
│   ├── runtime.py                # Shared Strands Bedrock + tool-grounded runtime
│   ├── journey_agent.py          # Journey Analysis Agent
│   ├── delay_agent.py            # Delay Risk Agent
│   ├── weather_agent.py          # Weather Intelligence Agent
│   ├── alternative_agent.py      # Alternative Planning Agent
│   └── decision_agent.py         # Decision Support Agent & Assistant
├── core/
│   ├── risk_engine.py            # Deterministic risk calculation engine
│   ├── journey_planner.py        # Single & multi-leg itinerary planner
│   ├── scenario_simulator.py     # 0-60m + custom delay simulator
│   └── validators.py             # Input validation & overnight crossover math
├── services/
│   ├── weather_service.py        # Live OpenWeatherMap + Simulation Mode
│   ├── railway_service.py        # Curated sample winter corridors & disclosure
│   ├── notification_service.py   # Alert rule engine
│   ├── aws_service.py            # Bedrock/DynamoDB/SNS/EventBridge clients
│   └── aws_lambda_handler.py     # Deployable EventBridge-triggered Lambda
├── components/
│   ├── interface.py              # Dark Navy & Light UI themes + cards
│   ├── dashboard.py              # KPI strips, calculation breakdown, status pills
│   └── charts.py                 # Interactive Plotly charts
├── data/
│   └── sample_journeys.csv       # Sample winter corridor templates
├── tests/
│   ├── test_risk_engine.py
│   ├── test_validators.py
│   ├── test_scenarios.py
│   └── test_services_and_agents.py
├── screenshots/                  # Place UI screenshots here for submission
├── DEMO_SCRIPT.md                # Under-3-minute Winter Hacks demo script
└── README.md
```

---

## 7. Installation & Local Setup

```bash
# 1. Clone the repository
git clone https://github.com/RAJ-15012006/aws_hackathon.git
cd aws_hackathon

# 2. Create and activate a virtual environment
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment variables (optional for local/simulation mode)
cp .env.example .env
# Edit .env to add OPENWEATHER_API_KEY and/or AWS credentials if available

# 5. Run the Streamlit app
streamlit run app.py
```

---

## 8. Environment Variables

See `.env.example` for all supported variables:

- `OPENWEATHER_API_KEY`: Optional OpenWeatherMap API key for live station weather/visibility.
- `AWS_REGION`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`: Optional AWS credentials for Bedrock, DynamoDB, SNS, and EventBridge.
- `BEDROCK_MODEL_ID`: Bedrock model identifier (default: `us.anthropic.claude-3-5-sonnet-20241022-v2:0`).
- `DYNAMODB_JOURNEYS_TABLE`, `DYNAMODB_ALERTS_TABLE`, `SNS_TOPIC_ARN`, `EVENTBRIDGE_BUS_NAME`: Optional AWS resource identifiers.
- `RISK_TIGHT_MARGIN_MIN`: Configurable tight-connection threshold in minutes (default: `20`).

---

## 9. Running Automated Tests

```bash
python3 -m pytest -v
```

Tests verify safe connections, tight connections, missed connections, critical insufficient-transfer cases, overnight midnight crossovers, zero/large delays, invalid input rejection, weather API failure & staleness handling, AWS Bedrock fallback execution, alert triggers, and the AWS Lambda handler.

---

## 10. Deployment

### Streamlit Community Cloud
1. Push this repository to GitHub (ensure `.env` is ignored via `.gitignore`).
2. Visit [share.streamlit.io](https://share.streamlit.io), select `RAJ-15012006/aws_hackathon`, and set `app.py` as the main file.
3. Add optional secrets (`OPENWEATHER_API_KEY`, AWS credentials) in Streamlit Secrets.

### AWS Cloud Setup (One-Command SAM Deployment)
A ready-to-deploy AWS SAM template is included at `template.yaml` to provision `FogGuardJourneys` and `FogGuardAlerts` DynamoDB tables, the `FogGuardPassengerAlerts` SNS topic, and the EventBridge-scheduled `FogGuardConnectionMonitor` Lambda function:

```bash
sam build && sam deploy --guided
```

Or configure manually:
1. Enable Amazon Bedrock model access in your AWS region.
2. Create DynamoDB tables `FogGuardJourneys` (partition key `journey_id`) and `FogGuardAlerts` (partition key `alert_id`).
3. Create an SNS topic and set `SNS_TOPIC_ARN` in `.env`.
4. Deploy `services.aws_lambda_handler.lambda_handler` behind an Amazon EventBridge schedule.

---

## 11. Limitations & Future Improvements

- **Railway Schedule Input**: Currently relies on user-entered timings and curated sample winter templates because no official free public Indian Railways live feed is connected.
- **Ephemeral Storage in Local Fallback Mode**: When running without AWS DynamoDB credentials on Streamlit Community Cloud, the local SQLite database (`data/fogguard_local.db`) is container-ephemeral and resets when the app restarts.
- **EventBridge Schedule**: Disabled (`Enabled: false`) by default in `template.yaml` until a target payload and deployed DynamoDB/SNS stack are provisioned.
- **Future Improvements**:
  - Integrate authorized national railway live-running APIs for automatic delay ingestion.
  - Add multi-passenger SMS/WhatsApp subscriptions via Amazon SNS.
  - Historical winter corridor delay forecasting using Amazon SageMaker.
