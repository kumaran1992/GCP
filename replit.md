# Google ADK Cost Monitoring Dashboard

## Overview
A comprehensive multi-agent cost tracking and monitoring system for Google's Agent Development Kit (ADK) on Google Cloud Platform (GCP). Built with Streamlit, this dashboard provides real-time visibility into agent costs, resource utilization, and billing.

## Architecture

### Multi-Agent System
The system implements four specialized agents:

1. **Coordinator Agent** (`agents/coordinator.py`)
   - Routes requests to appropriate specialized agents
   - Aggregates results from multiple agents
   - Manages routing decisions and load balancing

2. **Cost Analysis Agent** (`agents/cost_analysis.py`)
   - Calculates token costs per model
   - Tracks GCP service costs
   - Aggregates costs by user, agent, and model

3. **Resource Monitoring Agent** (`agents/resource_monitoring.py`)
   - Tracks latency metrics (P50, P95, P99)
   - Monitors error rates and retry counts
   - Analyzes model and tool usage patterns

4. **Billing Agent** (`agents/billing.py`)
   - Creates billing records per trace
   - Generates user billing summaries
   - Manages invoice queue

### Data Models (`models/schemas.py`)
- `CostEvent`: Captures all cost-related data per operation
- `TraceSpan`: Links agent calls with trace/span IDs
- `BillingRecord`: Aggregated billing per request
- `ValidationAlert`: Alert notifications for anomalies
- `CostOptimizationRecommendation`: AI-powered optimization suggestions

### Utilities
- `utils/validators.py`: Billing validation checks
- `utils/cost_optimizer.py`: Cost optimization analysis
- `data/sample_data.py`: Sample data generation for demo

## Project Structure
```
├── app.py                    # Main Streamlit entry point
├── pages/
│   ├── 1_Overview.py         # Global metrics dashboard
│   ├── 2_Agent_Metrics.py    # Per-agent performance
│   ├── 3_User_Billing.py     # User billing breakdown
│   ├── 4_Alerts_Validation.py # Alerts & validation
│   ├── 5_Cost_Optimization.py # Optimization recommendations
│   └── 6_Architecture.py     # System documentation
├── agents/
│   ├── base.py               # Base agent class
│   ├── coordinator.py        # Coordinator agent
│   ├── cost_analysis.py      # Cost analysis agent
│   ├── resource_monitoring.py # Resource monitoring agent
│   └── billing.py            # Billing agent
├── models/
│   └── schemas.py            # Pydantic data models
├── data/
│   └── sample_data.py        # Sample data generator
├── utils/
│   ├── validators.py         # Billing validators
│   └── cost_optimizer.py     # Cost optimization engine
└── .streamlit/
    └── config.toml           # Streamlit configuration
```

## GCP Services Tracked
- **Vertex AI**: Model calls, token usage, latency
- **Cloud Run**: Container invocations, compute time
- **Artifact Registry**: Storage usage, bandwidth
- **Agent Engine**: Agent executions, tool calls
- **Cloud Storage**: Object storage, operations
- **BigQuery**: Query bytes processed

## Key Features
- Real-time cost tracking across all GCP services
- Per-agent and per-user billing breakdown
- Latency percentile distributions (P50, P95, P99)
- Validation checks for billing accuracy
- AI-powered cost optimization recommendations
- Interactive filters and drill-down capabilities

## Running the Application
```bash
streamlit run app.py --server.port 5000
```

## Recent Changes
- Initial implementation with multi-agent architecture
- Streamlit dashboard with 6 pages
- Sample data generator for demonstration
- Validation and cost optimization engines
