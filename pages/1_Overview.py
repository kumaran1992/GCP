import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta

from data.sample_data import SampleDataGenerator
from models.schemas import AgentType, GCPService

st.set_page_config(page_title="Overview - ADK Cost Monitor", page_icon="📊", layout="wide")

st.title("📊 Global Overview")
st.markdown("Real-time monitoring of your Google ADK multi-agent system costs and performance.")

@st.cache_data(ttl=300)
def load_data():
    generator = SampleDataGenerator(seed=42)
    events = generator.generate_cost_events(num_events=1500, days_back=30)
    return events, generator

events, generator = load_data()

col1, col2, col3 = st.columns(3)
with col1:
    days_filter = st.selectbox("Time Range", [7, 14, 30], index=2, format_func=lambda x: f"Last {x} days")
with col2:
    agent_filter = st.multiselect(
        "Agents",
        options=[a.value for a in AgentType],
        default=[a.value for a in AgentType]
    )
with col3:
    model_filter = st.multiselect(
        "Models",
        options=["gemini-1.5-pro", "gemini-1.5-flash", "gemini-1.0-pro", "text-bison"],
        default=["gemini-1.5-pro", "gemini-1.5-flash", "gemini-1.0-pro", "text-bison"]
    )

cutoff_date = datetime.utcnow() - timedelta(days=days_filter)
filtered_events = [
    e for e in events
    if e.timestamp >= cutoff_date
    and e.agent_type.value in agent_filter
    and (e.model_info is None or e.model_info.model_name in model_filter)
]

metrics = generator.calculate_metrics(filtered_events)

st.markdown("---")
st.subheader("Key Performance Indicators")

kpi1, kpi2, kpi3, kpi4, kpi5 = st.columns(5)

with kpi1:
    st.metric(
        label="Total Cost",
        value=f"${metrics.get('total_cost_usd', 0):.2f}",
        delta=f"{metrics.get('avg_cost_per_request', 0)*1000:.2f}¢/req"
    )

with kpi2:
    st.metric(
        label="Total Requests",
        value=f"{metrics.get('total_requests', 0):,}",
        delta=f"{metrics.get('unique_traces', 0)} traces"
    )

with kpi3:
    st.metric(
        label="Total Tokens",
        value=f"{metrics.get('total_tokens', 0):,}",
        delta=f"{metrics.get('avg_tokens_per_request', 0):.0f} avg/req"
    )

with kpi4:
    st.metric(
        label="Avg Latency",
        value=f"{metrics.get('avg_latency_ms', 0):.0f}ms",
        delta=f"P95: {metrics.get('p95_latency_ms', 0):.0f}ms"
    )

with kpi5:
    error_rate = metrics.get('error_rate', 0)
    st.metric(
        label="Error Rate",
        value=f"{error_rate:.1f}%",
        delta=f"{metrics.get('error_count', 0)} errors",
        delta_color="inverse"
    )

st.markdown("---")

col1, col2 = st.columns(2)

with col1:
    st.subheader("Cost Over Time")
    time_series = generator.generate_time_series_data(filtered_events)
    daily_data = time_series["daily"]
    
    if daily_data:
        df_daily = pd.DataFrame([
            {"date": k, "cost": v} for k, v in sorted(daily_data.items())
        ])
        fig = px.area(
            df_daily, x="date", y="cost",
            title="Daily Cost Trend",
            labels={"date": "Date", "cost": "Cost (USD)"}
        )
        fig.update_layout(height=350)
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No data available for the selected period")

with col2:
    st.subheader("Cost by Agent Type")
    agent_costs = generator.aggregate_by_dimension(filtered_events, "agent")
    
    if agent_costs:
        df_agents = pd.DataFrame([
            {"agent": k, "cost": v} for k, v in agent_costs.items()
        ])
        fig = px.pie(
            df_agents, values="cost", names="agent",
            title="Cost Distribution by Agent",
            hole=0.4
        )
        fig.update_layout(height=350)
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No agent data available")

col3, col4 = st.columns(2)

with col3:
    st.subheader("Cost by GCP Service")
    service_costs = generator.aggregate_by_dimension(filtered_events, "service")
    
    if service_costs:
        df_services = pd.DataFrame([
            {"service": k, "cost": v} for k, v in sorted(service_costs.items(), key=lambda x: x[1], reverse=True)
        ])
        fig = px.bar(
            df_services, x="service", y="cost",
            title="GCP Service Costs",
            labels={"service": "Service", "cost": "Cost (USD)"},
            color="cost",
            color_continuous_scale="Blues"
        )
        fig.update_layout(height=350, showlegend=False)
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No service data available")

with col4:
    st.subheader("Cost by Model")
    model_costs = generator.aggregate_by_dimension(filtered_events, "model")
    
    if model_costs:
        df_models = pd.DataFrame([
            {"model": k, "cost": v} for k, v in sorted(model_costs.items(), key=lambda x: x[1], reverse=True)
        ])
        fig = px.bar(
            df_models, x="model", y="cost",
            title="Model Costs",
            labels={"model": "Model", "cost": "Cost (USD)"},
            color="cost",
            color_continuous_scale="Greens"
        )
        fig.update_layout(height=350, showlegend=False)
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No model data available")

st.markdown("---")
st.subheader("Top Expensive Users")

user_costs = generator.aggregate_by_dimension(filtered_events, "user")
if user_costs:
    top_users = sorted(user_costs.items(), key=lambda x: x[1], reverse=True)[:10]
    df_users = pd.DataFrame([
        {
            "User ID": u[0],
            "Total Cost (USD)": f"${u[1]:.4f}",
            "% of Total": f"{(u[1]/sum(user_costs.values()))*100:.1f}%"
        }
        for u in top_users
    ])
    st.dataframe(df_users, use_container_width=True, hide_index=True)
else:
    st.info("No user data available")

st.markdown("---")
st.subheader("Request Trace Analysis")

traces = generator.aggregate_by_trace(filtered_events)
if traces:
    recent_traces = sorted(traces.items(), key=lambda x: x[1]["start_time"], reverse=True)[:20]
    df_traces = pd.DataFrame([
        {
            "Trace ID": t[0][:12] + "...",
            "User": t[1]["user_id"],
            "Agents": ", ".join(t[1]["agents_involved"]),
            "Events": len(t[1]["events"]),
            "Tokens": t[1]["total_tokens"],
            "Cost (USD)": f"${t[1]['total_cost']:.6f}",
            "Duration (ms)": f"{t[1]['duration_ms']:.0f}",
            "Status": "Error" if t[1]["has_error"] else "Success"
        }
        for t in recent_traces
    ])
    st.dataframe(df_traces, use_container_width=True, hide_index=True)
else:
    st.info("No trace data available")
