import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta
import statistics

from data.sample_data import SampleDataGenerator
from models.schemas import AgentType
from agents import CoordinatorAgent, CostAnalysisAgent, ResourceMonitoringAgent, BillingAgent

st.set_page_config(page_title="Agent Metrics - ADK Cost Monitor", page_icon="🤖", layout="wide")

st.title("🤖 Per-Agent Metrics")
st.markdown("Detailed performance and cost metrics for each agent in the multi-agent system.")

@st.cache_data(ttl=300)
def load_data():
    generator = SampleDataGenerator(seed=42)
    events = generator.generate_cost_events(num_events=1500, days_back=30)
    return events, generator

events, generator = load_data()

col1, col2 = st.columns(2)
with col1:
    selected_agent = st.selectbox(
        "Select Agent",
        options=[a.value for a in AgentType],
        format_func=lambda x: x.replace("_", " ").title()
    )
with col2:
    days_filter = st.selectbox("Time Range", [7, 14, 30], index=2, format_func=lambda x: f"Last {x} days")

cutoff_date = datetime.utcnow() - timedelta(days=days_filter)
agent_events = [
    e for e in events
    if e.timestamp >= cutoff_date and e.agent_type.value == selected_agent
]

st.markdown("---")

st.subheader(f"📈 {selected_agent.replace('_', ' ').title()} Agent Overview")

if agent_events:
    latencies = [e.latency_ms for e in agent_events]
    tokens = [e.token_usage.total_tokens for e in agent_events if e.token_usage]
    errors = [e for e in agent_events if e.error_type]
    
    total_cost = sum(
        (e.token_usage.total_tokens / 1000) * 0.001 + e.gcp_cost_usd
        for e in agent_events if e.token_usage
    )
    
    kpi1, kpi2, kpi3, kpi4, kpi5 = st.columns(5)
    
    with kpi1:
        st.metric("Total Requests", f"{len(agent_events):,}")
    with kpi2:
        st.metric("Total Cost", f"${total_cost:.4f}")
    with kpi3:
        st.metric("Avg Latency", f"{statistics.mean(latencies):.0f}ms" if latencies else "N/A")
    with kpi4:
        st.metric("Total Tokens", f"{sum(tokens):,}" if tokens else "N/A")
    with kpi5:
        error_rate = len(errors) / len(agent_events) * 100 if agent_events else 0
        st.metric("Error Rate", f"{error_rate:.1f}%")
    
    st.markdown("---")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("Latency Distribution")
        if latencies:
            fig = px.histogram(
                x=latencies,
                nbins=50,
                title="Request Latency Distribution",
                labels={"x": "Latency (ms)", "y": "Count"}
            )
            
            p50 = sorted(latencies)[int(len(latencies) * 0.5)]
            p95 = sorted(latencies)[int(len(latencies) * 0.95)]
            p99 = sorted(latencies)[int(len(latencies) * 0.99)]
            
            fig.add_vline(x=p50, line_dash="dash", line_color="green", annotation_text=f"P50: {p50:.0f}ms")
            fig.add_vline(x=p95, line_dash="dash", line_color="orange", annotation_text=f"P95: {p95:.0f}ms")
            fig.add_vline(x=p99, line_dash="dash", line_color="red", annotation_text=f"P99: {p99:.0f}ms")
            
            fig.update_layout(height=350)
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No latency data available")
    
    with col2:
        st.subheader("Token Usage Distribution")
        if tokens:
            fig = px.histogram(
                x=tokens,
                nbins=50,
                title="Token Usage per Request",
                labels={"x": "Tokens", "y": "Count"},
                color_discrete_sequence=["#636EFA"]
            )
            fig.update_layout(height=350)
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No token data available")
    
    st.markdown("---")
    
    col3, col4 = st.columns(2)
    
    with col3:
        st.subheader("Requests Over Time")
        daily_counts = {}
        for e in agent_events:
            day = e.timestamp.strftime("%Y-%m-%d")
            daily_counts[day] = daily_counts.get(day, 0) + 1
        
        if daily_counts:
            df = pd.DataFrame([
                {"date": k, "requests": v} for k, v in sorted(daily_counts.items())
            ])
            fig = px.line(
                df, x="date", y="requests",
                title="Daily Request Volume",
                markers=True
            )
            fig.update_layout(height=350)
            st.plotly_chart(fig, use_container_width=True)
    
    with col4:
        st.subheader("Cost Over Time")
        daily_costs = {}
        for e in agent_events:
            day = e.timestamp.strftime("%Y-%m-%d")
            cost = (e.token_usage.total_tokens / 1000) * 0.001 + e.gcp_cost_usd if e.token_usage else e.gcp_cost_usd
            daily_costs[day] = daily_costs.get(day, 0) + cost
        
        if daily_costs:
            df = pd.DataFrame([
                {"date": k, "cost": v} for k, v in sorted(daily_costs.items())
            ])
            fig = px.area(
                df, x="date", y="cost",
                title="Daily Cost",
                labels={"cost": "Cost (USD)"}
            )
            fig.update_layout(height=350)
            st.plotly_chart(fig, use_container_width=True)
    
    st.markdown("---")
    st.subheader("Model Usage Breakdown")
    
    model_stats = {}
    for e in agent_events:
        if e.model_info:
            model = e.model_info.model_name
            if model not in model_stats:
                model_stats[model] = {"count": 0, "tokens": 0, "latency": [], "errors": 0}
            model_stats[model]["count"] += 1
            if e.token_usage:
                model_stats[model]["tokens"] += e.token_usage.total_tokens
            model_stats[model]["latency"].append(e.latency_ms)
            if e.error_type:
                model_stats[model]["errors"] += 1
    
    if model_stats:
        df_models = pd.DataFrame([
            {
                "Model": model,
                "Requests": stats["count"],
                "Total Tokens": f"{stats['tokens']:,}",
                "Avg Latency (ms)": f"{statistics.mean(stats['latency']):.0f}" if stats["latency"] else "N/A",
                "Error Count": stats["errors"],
                "Error Rate": f"{(stats['errors']/stats['count'])*100:.1f}%" if stats["count"] > 0 else "0%"
            }
            for model, stats in model_stats.items()
        ])
        st.dataframe(df_models, use_container_width=True, hide_index=True)
    
    st.markdown("---")
    st.subheader("Error Analysis")
    
    if errors:
        error_types = {}
        for e in errors:
            error_types[e.error_type] = error_types.get(e.error_type, 0) + 1
        
        col1, col2 = st.columns(2)
        
        with col1:
            df_errors = pd.DataFrame([
                {"error_type": k, "count": v} for k, v in error_types.items()
            ])
            fig = px.pie(
                df_errors, values="count", names="error_type",
                title="Error Distribution by Type"
            )
            fig.update_layout(height=300)
            st.plotly_chart(fig, use_container_width=True)
        
        with col2:
            retry_stats = {
                "0 retries": len([e for e in errors if e.retry_count == 0]),
                "1 retry": len([e for e in errors if e.retry_count == 1]),
                "2+ retries": len([e for e in errors if e.retry_count >= 2])
            }
            df_retries = pd.DataFrame([
                {"retries": k, "count": v} for k, v in retry_stats.items()
            ])
            fig = px.bar(
                df_retries, x="retries", y="count",
                title="Retry Distribution"
            )
            fig.update_layout(height=300)
            st.plotly_chart(fig, use_container_width=True)
    else:
        st.success("No errors recorded for this agent in the selected period!")

else:
    st.warning("No data available for the selected agent and time period.")

st.markdown("---")
st.subheader("🔄 All Agents Comparison")

all_agent_stats = {}
for agent_type in AgentType:
    agent_evts = [e for e in events if e.timestamp >= cutoff_date and e.agent_type == agent_type]
    if agent_evts:
        latencies = [e.latency_ms for e in agent_evts]
        all_agent_stats[agent_type.value] = {
            "Requests": len(agent_evts),
            "Avg Latency (ms)": round(statistics.mean(latencies), 0) if latencies else 0,
            "P95 Latency (ms)": round(sorted(latencies)[int(len(latencies) * 0.95)], 0) if len(latencies) > 1 else 0,
            "Error Rate": f"{len([e for e in agent_evts if e.error_type])/len(agent_evts)*100:.1f}%",
            "Total Tokens": sum(e.token_usage.total_tokens for e in agent_evts if e.token_usage)
        }

if all_agent_stats:
    df_comparison = pd.DataFrame(all_agent_stats).T
    df_comparison.index.name = "Agent"
    st.dataframe(df_comparison, use_container_width=True)
