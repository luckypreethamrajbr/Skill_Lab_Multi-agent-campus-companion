# Live Engineering Project Demonstration Guide

## 1. Pre-Demo Environment & Hardware/Software Fallback Plans
- **Rule of Zero Live Surprises**: Never assume campus Wi-Fi, cloud APIs, Bluetooth/MQTT brokers, or external hardware sensors will behave flawlessly under judging spotlights.
- **Mandatory 3-Tier Fallback Matrix**:
  1. **Tier 1 (Primary Live Mode)**: Real hardware sensors / live IoT telemetry / live API calls running on a clean, pre-tested branch.
  2. **Tier 2 (Simulated / Local Replay Mode)**: Built-in deterministic simulator or local replay script (e.g., replaying recorded smart-grid voltage/current CSV telemetry over a local WebSocket/SQLite stream) toggled by one switch or preset button.
  3. **Tier 3 (Offline Media Fallback)**: Pre-recorded 1080p MP4 demonstration video + exported architecture/metrics screenshots stored locally on disk.
- **Hardware & IoT Checklist**:
  - Label every jumper wire, microcontroller pinout, power rail, and IP/COM port.
  - Carry spare USB cables, power bank, multimeter, and pre-flashed backup microcontroller/SD card.
  - Test startup-to-ready time (`< 60 seconds`) after a hard power cycle.

## 2. System Architecture & Explainability Artifacts
- **Print & Display an Architecture Diagram**: Include both a high-level system architecture slide and an in-app architecture/trace view showing data flow from ingestion (sensors/inputs) -> processing/analytics -> storage -> monitoring dashboard/alerts.
- **Explain Failure Modes Upfront**: Examiners award higher marks when students explicitly demonstrate *how* the system detects anomalies, handles missing packets, validates inputs, and logs operational state.
- **Traceability View**: Expose live logs, status indicators, and database records in the UI so evaluators can verify real processing rather than hardcoded mock outputs.

## 3. Academic & Evaluation Rubric Alignment
Map every demo checkpoint directly to common engineering evaluation criteria:
- **Problem Relevance & Clarity (15–20%)**: Clearly articulate the real-world target system (e.g., smart grid load monitoring, campus energy optimization, automated QA) and measurable success criteria.
- **System Design & Modularity (20–25%)**: Show clean separation across modules (acquisition/ingestion, processing/agents, storage, UI) and justify technology choices.
- **Working Implementation & Integration (30–35%)**: Demonstrate end-to-end execution live from input/sensor event to persisted database state and actionable dashboard output.
- **Testing, Edge Cases & Reliability (15–20%)**: Show unit/integration checks, input validation, fault injection, and graceful recovery.
- **Documentation & Presentation (10–15%)**: Provide README setup instructions, schema documentation, and crisp team Q&A delivery.

## 4. Edge-Case & Fault-Injection Testing Before Judging
Run and document these concrete verification scenarios before your live demonstration:
- **Invalid or Empty Input Handling**: Verify the UI rejects empty fields, malformed payloads, or out-of-range telemetry readings with clear user-facing error alerts rather than stack traces.
- **Sensor / API Disconnect Simulation**: Disconnect a sensor stream or trigger an API timeout and confirm the system logs the fault, triggers fallback/retry behavior, and alerts the operator cleanly.
- **Spike / Anomaly Detection Scenario**: Inject an abnormal threshold breach (e.g., over-voltage, load spike, packet burst) in smart-grid or monitoring pipelines to verify alert thresholds and state updates trigger within SLA.
- **Cold-Start & Pre-Seeded State**: Confirm the application launches smoothly on a fresh boot with seeded baseline metrics AND persists new live runs cleanly in SQLite/storage.

## 5. Live Demo Script (5-Minute Structure)
- **0:00–0:45**: Problem statement, real-world constraints, and evaluation goal.
- **0:45–1:45**: Walk through system architecture diagram and modular data flow.
- **1:45–3:45**: Live end-to-end execution (normal operating scenario + deliberate edge-case/anomaly trigger + trace/database verification).
- **3:45–4:30**: Review test results, fallback resilience, and performance metrics.
- **4:30–5:00**: Summary of limitations, realistic deployment roadmap, and transition to panel Q&A.
