import streamlit as st

st.set_page_config(
    page_title="ADK Cost Monitor",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.title("📊 Google ADK Cost Monitoring Dashboard")
st.markdown("### Multi-Agent System for Cost Tracking, Resource Monitoring & Billing")

st.markdown("""
Welcome to the **Google Agent Development Kit (ADK) Cost Monitoring System**. 
This dashboard provides comprehensive visibility into your multi-agent system's costs, 
resource utilization, and billing across GCP services.
""")

st.markdown("---")

col1, col2, col3 = st.columns(3)

with col1:
    st.markdown("### 🎯 Multi-Agent Architecture")
    st.markdown("""
    - **Coordinator Agent**: Routes requests and aggregates results
    - **Cost Analysis Agent**: Token accounting and cost tracking
    - **Resource Monitoring Agent**: Latency, errors, and utilization
    - **Billing Agent**: Invoice generation and user billing
    """)

with col2:
    st.markdown("### 📈 Key Features")
    st.markdown("""
    - Real-time cost tracking across GCP services
    - Per-agent and per-user billing breakdown
    - Latency percentiles (P50, P95, P99)
    - Validation checks and alert monitoring
    - Cost optimization recommendations
    """)

with col3:
    st.markdown("### ☁️ GCP Services Tracked")
    st.markdown("""
    - Vertex AI (model calls & tokens)
    - Cloud Run (container invocations)
    - Artifact Registry (storage)
    - Agent Engine (executions)
    - Cloud Storage & BigQuery
    """)

st.markdown("---")

st.subheader("🚀 Getting Started")

st.markdown("""
Navigate using the sidebar to explore different views:

| Page | Description |
|------|-------------|
| **Overview** | Global KPIs, cost trends, and top metrics |
| **Agent Metrics** | Detailed performance metrics per agent |
| **User Billing** | Per-user cost breakdown and transaction logs |
| **Alerts & Validation** | Active alerts, validation checks, error analysis |
| **Cost Optimization** | AI-powered recommendations to reduce costs |
| **Architecture** | System design and data schemas documentation |
""")

st.markdown("---")

st.subheader("📊 Quick Stats")

from data.sample_data import SampleDataGenerator
from datetime import datetime, timedelta

@st.cache_data(ttl=300)
def load_quick_stats():
    generator = SampleDataGenerator(seed=42)
    events = generator.generate_cost_events(num_events=1500, days_back=30)
    cutoff = datetime.utcnow() - timedelta(days=7)
    recent = [e for e in events if e.timestamp >= cutoff]
    metrics = generator.calculate_metrics(recent)
    return metrics

metrics = load_quick_stats()

kpi1, kpi2, kpi3, kpi4 = st.columns(4)

with kpi1:
    st.metric("7-Day Cost", f"${metrics.get('total_cost_usd', 0):.2f}")
with kpi2:
    st.metric("Total Requests", f"{metrics.get('total_requests', 0):,}")
with kpi3:
    st.metric("Avg Latency", f"{metrics.get('avg_latency_ms', 0):.0f}ms")
with kpi4:
    st.metric("Error Rate", f"{metrics.get('error_rate', 0):.1f}%")

st.markdown("---")

st.info("👈 Select a page from the sidebar to explore detailed metrics and analysis.")

st.markdown("""
---
<div style='text-align: center; color: #888; font-size: 0.9em;'>
Built for Google ADK Multi-Agent Cost Tracking & Monitoring
</div>
""", unsafe_allow_html=True)
