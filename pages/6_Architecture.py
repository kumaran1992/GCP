import streamlit as st
import plotly.graph_objects as go

st.set_page_config(page_title="Architecture - ADK Cost Monitor", page_icon="🏗️", layout="wide")

st.title("🏗️ Multi-Agent Architecture")
st.markdown("System design documentation for the Google ADK cost tracking and monitoring system.")

st.markdown("---")

st.subheader("📐 Architecture Overview")

st.markdown("""
This system implements a multi-agent architecture for comprehensive cost tracking, resource monitoring, 
and billing in Google Cloud Platform's Agent Development Kit (ADK) environment.
""")

fig = go.Figure()

nodes = [
    {"id": "user", "x": 0, "y": 2, "label": "User Request", "color": "#E8F4FD"},
    {"id": "coordinator", "x": 1, "y": 2, "label": "Coordinator Agent", "color": "#FFF3E0"},
    {"id": "cost", "x": 2, "y": 3, "label": "Cost Analysis Agent", "color": "#E8F5E9"},
    {"id": "resource", "x": 2, "y": 2, "label": "Resource Monitoring Agent", "color": "#F3E5F5"},
    {"id": "billing", "x": 2, "y": 1, "label": "Billing Agent", "color": "#FCE4EC"},
    {"id": "dashboard", "x": 3, "y": 2, "label": "Streamlit Dashboard", "color": "#E3F2FD"},
]

for node in nodes:
    fig.add_trace(go.Scatter(
        x=[node["x"]], y=[node["y"]],
        mode="markers+text",
        marker=dict(size=60, color=node["color"], line=dict(width=2, color="#333")),
        text=[node["label"]],
        textposition="bottom center",
        hoverinfo="text",
        showlegend=False
    ))

edges = [
    (0, 0, 1, 0),
    (1, 0, 2, 1),
    (1, 0, 2, 0),
    (1, 0, 2, -1),
    (2, 1, 3, 0),
    (2, 0, 3, 0),
    (2, -1, 3, 0),
]

for e in edges:
    fig.add_trace(go.Scatter(
        x=[e[0], e[2]], y=[2 + e[1], 2 + e[3]],
        mode="lines",
        line=dict(width=2, color="#888"),
        showlegend=False
    ))

fig.update_layout(
    title="Multi-Agent System Flow",
    xaxis=dict(showgrid=False, zeroline=False, showticklabels=False, range=[-0.5, 3.5]),
    yaxis=dict(showgrid=False, zeroline=False, showticklabels=False, range=[0, 4]),
    height=400,
    plot_bgcolor="white"
)

st.plotly_chart(fig, use_container_width=True)

st.markdown("---")

col1, col2 = st.columns(2)

with col1:
    st.subheader("🎯 Coordinator Agent")
    st.markdown("""
    **Role:** Routes requests and aggregates results from specialized agents.
    
    **Inputs:**
    - User requests with intent classification
    - Request metadata (user ID, trace ID, priority)
    - Historical routing patterns
    
    **Outputs:**
    - Routing decisions to specialized agents
    - Aggregated results with unified response
    - Performance metrics for routing optimization
    
    **Responsibilities:**
    - Request classification and routing
    - Load balancing across agents
    - Result aggregation and formatting
    - Fallback handling for failed agents
    """)

with col2:
    st.subheader("💰 Cost Analysis Agent")
    st.markdown("""
    **Role:** Analyzes and tracks costs across all model calls and GCP services.
    
    **Inputs:**
    - Cost events with token usage
    - Model pricing configurations
    - GCP service usage metrics
    
    **Outputs:**
    - Enriched cost records with breakdown
    - Per-agent and per-user cost summaries
    - Cost trend analysis
    
    **Responsibilities:**
    - Token cost calculation by model
    - GCP service cost aggregation
    - Cost attribution to users/requests
    - Anomaly detection in spending
    """)

col3, col4 = st.columns(2)

with col3:
    st.subheader("📊 Resource Monitoring Agent")
    st.markdown("""
    **Role:** Monitors system resources, latency, and error rates.
    
    **Inputs:**
    - Latency measurements per request
    - Error events and retry information
    - Concurrency and throughput metrics
    
    **Outputs:**
    - Resource utilization snapshots
    - Latency percentile distributions (P50, P95, P99)
    - Error rate trends and alerts
    
    **Responsibilities:**
    - Real-time latency tracking
    - Error pattern analysis
    - Model and tool usage analytics
    - Performance threshold alerting
    """)

with col4:
    st.subheader("📄 Billing Agent")
    st.markdown("""
    **Role:** Generates billing records and user invoices.
    
    **Inputs:**
    - Validated cost events
    - Billing period configurations
    - User account information
    
    **Outputs:**
    - Billing records per trace
    - User billing summaries
    - Invoice generation queue
    
    **Responsibilities:**
    - Billing record creation
    - Cost aggregation by period
    - User billing summary generation
    - Invoice queue management
    """)

st.markdown("---")

st.subheader("📋 Trace & Span Schema")

st.markdown("""
All agent calls are linked through a consistent trace ID / span ID schema:
""")

trace_schema = """
```
TraceSpan {
    trace_id: string (UUID)      // Unique ID for entire user request
    span_id: string (UUID)       // Unique ID for this operation
    parent_span_id: string?      // Parent span for nested operations
    operation_name: string       // Descriptive operation name
    agent_type: AgentType        // Which agent owns this span
    user_id: string              // User who initiated the request
    request_id: string           // Original request identifier
    
    start_time: datetime         // When operation started
    end_time: datetime?          // When operation completed
    duration_ms: float?          // Computed duration
    
    status: string               // in_progress | completed | error
    cost_events: [CostEvent]     // Associated cost events
    child_spans: [string]        // Child span IDs
    
    tags: {string: string}       // Searchable metadata
    logs: [{...}]                // Structured log entries
}
```
"""

st.code(trace_schema, language="python")

st.markdown("---")

st.subheader("💵 Cost Event Format")

cost_event_schema = """
```
CostEvent {
    event_id: string (UUID)       // Unique event identifier
    trace_id: string              // Links to parent trace
    span_id: string               // Links to specific span
    timestamp: datetime           // When event occurred
    
    agent_type: AgentType         // coordinator | cost_analysis | resource_monitoring | billing
    user_id: string               // For cost attribution
    request_id: string            // Original request
    
    // Model Usage
    model_info: {
        model_name: string        // e.g., "gemini-1.5-pro"
        model_version: string     // e.g., "001"
        provider: string          // e.g., "google"
    }
    token_usage: {
        prompt_tokens: int        // Input tokens
        completion_tokens: int    // Output tokens
        total_tokens: int         // Total tokens used
    }
    
    // GCP Service Costs
    gcp_service: GCPService       // vertex_ai | cloud_run | artifact_registry | agent_engine
    gcp_cost_usd: float           // Direct GCP charges
    
    // Tool & API Calls
    tool_calls: [{name, latency_ms, error?}]
    external_api_calls: [{name, cost, latency_ms}]
    
    // Performance
    latency_ms: float             // Request latency
    execution_time_ms: float      // Total execution time
    
    // Error Handling
    error_type: string?           // timeout | rate_limit | invalid_response
    retry_count: int              // Number of retries
    fallback_used: bool           // Whether fallback was triggered
    
    metadata: {string: any}       // Additional context
}
```
"""

st.code(cost_event_schema, language="python")

st.markdown("---")

st.subheader("✅ Validation Checks")

validation_checks = [
    {
        "check": "Token Count Validation",
        "description": "Verify prompt + completion = total tokens",
        "implementation": "Cross-check computed total against reported total"
    },
    {
        "check": "Provider API Cross-Check",
        "description": "Compare tracked tokens against provider usage APIs",
        "implementation": "Periodic reconciliation with GCP billing data"
    },
    {
        "check": "Duplicate Event Detection",
        "description": "Prevent double-counting of cost events",
        "implementation": "Unique event_id tracking with deduplication"
    },
    {
        "check": "Retry Billing Validation",
        "description": "Ensure retries don't inflate costs",
        "implementation": "Track retry_count and verify billing once per successful completion"
    },
    {
        "check": "Trace Completeness",
        "description": "Detect missing spans or events",
        "implementation": "Validate all traces have expected spans before billing"
    },
    {
        "check": "Threshold Alerts",
        "description": "Alert on cost or error rate spikes",
        "implementation": "Configurable thresholds with real-time monitoring"
    }
]

st.table(validation_checks)

st.markdown("---")

st.subheader("🔧 GCP Services Tracked")

gcp_services = [
    {"Service": "Vertex AI", "Key": "vertex_ai", "Tracked Metrics": "Model calls, token usage, latency", "Cost Basis": "Per-token pricing"},
    {"Service": "Cloud Run", "Key": "cloud_run", "Tracked Metrics": "Container invocations, compute time", "Cost Basis": "Per-request + CPU/memory"},
    {"Service": "Artifact Registry", "Key": "artifact_registry", "Tracked Metrics": "Storage usage, download bandwidth", "Cost Basis": "Per-GB storage/transfer"},
    {"Service": "Agent Engine", "Key": "agent_engine", "Tracked Metrics": "Agent executions, tool calls", "Cost Basis": "Per-execution"},
    {"Service": "Cloud Storage", "Key": "cloud_storage", "Tracked Metrics": "Object storage, operations", "Cost Basis": "Per-GB + operations"},
    {"Service": "BigQuery", "Key": "bigquery", "Tracked Metrics": "Query bytes processed", "Cost Basis": "Per-TB scanned"}
]

st.table(gcp_services)
