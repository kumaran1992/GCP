import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta

from data.sample_data import SampleDataGenerator
from models.schemas import AgentType, GCPService

st.set_page_config(page_title="User Billing - ADK Cost Monitor", page_icon="💰", layout="wide")

st.title("💰 Per-User Billing")
st.markdown("Detailed billing breakdown and cost attribution for each user.")

@st.cache_data(ttl=300)
def load_data():
    generator = SampleDataGenerator(seed=42)
    events = generator.generate_cost_events(num_events=1500, days_back=30)
    return events, generator

events, generator = load_data()

all_users = list(set(e.user_id for e in events))

col1, col2 = st.columns(2)
with col1:
    selected_user = st.selectbox("Select User", options=sorted(all_users))
with col2:
    days_filter = st.selectbox("Billing Period", [7, 14, 30], index=2, format_func=lambda x: f"Last {x} days")

cutoff_date = datetime.utcnow() - timedelta(days=days_filter)
user_events = [
    e for e in events
    if e.timestamp >= cutoff_date and e.user_id == selected_user
]

st.markdown("---")

st.subheader(f"📋 Billing Summary for {selected_user}")

if user_events:
    total_cost = 0.0
    model_costs = {}
    service_costs = {}
    agent_costs = {}
    daily_costs = {}
    total_tokens = 0
    
    for e in user_events:
        cost = e.gcp_cost_usd
        if e.token_usage and e.model_info:
            pricing = {
                "gemini-1.5-pro": 0.00125,
                "gemini-1.5-flash": 0.000075,
                "gemini-1.0-pro": 0.0005,
                "text-bison": 0.0005
            }
            model_cost = (e.token_usage.total_tokens / 1000) * pricing.get(e.model_info.model_name, 0.001)
            cost += model_cost
            model_costs[e.model_info.model_name] = model_costs.get(e.model_info.model_name, 0) + model_cost
            total_tokens += e.token_usage.total_tokens
        
        if e.gcp_service:
            service_costs[e.gcp_service.value] = service_costs.get(e.gcp_service.value, 0) + e.gcp_cost_usd
        
        agent_costs[e.agent_type.value] = agent_costs.get(e.agent_type.value, 0) + cost
        
        day = e.timestamp.strftime("%Y-%m-%d")
        daily_costs[day] = daily_costs.get(day, 0) + cost
        
        total_cost += cost
    
    kpi1, kpi2, kpi3, kpi4 = st.columns(4)
    
    with kpi1:
        st.metric("Total Bill", f"${total_cost:.4f}")
    with kpi2:
        st.metric("Total Requests", f"{len(user_events):,}")
    with kpi3:
        st.metric("Total Tokens", f"{total_tokens:,}")
    with kpi4:
        avg_cost = total_cost / len(user_events) if user_events else 0
        st.metric("Avg Cost/Request", f"${avg_cost:.6f}")
    
    st.markdown("---")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("Cost Breakdown by Model")
        if model_costs:
            df = pd.DataFrame([
                {"Model": k, "Cost (USD)": v} for k, v in sorted(model_costs.items(), key=lambda x: x[1], reverse=True)
            ])
            fig = px.pie(
                df, values="Cost (USD)", names="Model",
                title="Model Cost Distribution",
                hole=0.4
            )
            fig.update_layout(height=350)
            st.plotly_chart(fig, use_container_width=True)
            
            st.dataframe(
                df.assign(**{"Cost (USD)": df["Cost (USD)"].apply(lambda x: f"${x:.6f}")}),
                use_container_width=True,
                hide_index=True
            )
        else:
            st.info("No model cost data available")
    
    with col2:
        st.subheader("Cost Breakdown by GCP Service")
        if service_costs:
            df = pd.DataFrame([
                {"Service": k, "Cost (USD)": v} for k, v in sorted(service_costs.items(), key=lambda x: x[1], reverse=True)
            ])
            fig = px.pie(
                df, values="Cost (USD)", names="Service",
                title="GCP Service Cost Distribution",
                hole=0.4
            )
            fig.update_layout(height=350)
            st.plotly_chart(fig, use_container_width=True)
            
            st.dataframe(
                df.assign(**{"Cost (USD)": df["Cost (USD)"].apply(lambda x: f"${x:.6f}")}),
                use_container_width=True,
                hide_index=True
            )
        else:
            st.info("No service cost data available")
    
    st.markdown("---")
    
    col3, col4 = st.columns(2)
    
    with col3:
        st.subheader("Cost by Agent")
        if agent_costs:
            df = pd.DataFrame([
                {"Agent": k.replace("_", " ").title(), "Cost (USD)": v} 
                for k, v in sorted(agent_costs.items(), key=lambda x: x[1], reverse=True)
            ])
            fig = px.bar(
                df, x="Agent", y="Cost (USD)",
                title="Cost by Agent Type",
                color="Cost (USD)",
                color_continuous_scale="Viridis"
            )
            fig.update_layout(height=350, showlegend=False)
            st.plotly_chart(fig, use_container_width=True)
    
    with col4:
        st.subheader("Daily Cost Trend")
        if daily_costs:
            df = pd.DataFrame([
                {"Date": k, "Cost (USD)": v} for k, v in sorted(daily_costs.items())
            ])
            fig = px.area(
                df, x="Date", y="Cost (USD)",
                title="Daily Spending"
            )
            fig.update_layout(height=350)
            st.plotly_chart(fig, use_container_width=True)
    
    st.markdown("---")
    st.subheader("📄 Detailed Transaction Log")
    
    df_transactions = pd.DataFrame([
        {
            "Timestamp": e.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
            "Trace ID": e.trace_id[:8] + "...",
            "Agent": e.agent_type.value.replace("_", " ").title(),
            "Model": e.model_info.model_name if e.model_info else "N/A",
            "Tokens": e.token_usage.total_tokens if e.token_usage else 0,
            "GCP Service": e.gcp_service.value if e.gcp_service else "N/A",
            "Cost (USD)": f"${((e.token_usage.total_tokens / 1000) * 0.001 if e.token_usage else 0) + e.gcp_cost_usd:.6f}",
            "Status": "Error" if e.error_type else "Success"
        }
        for e in sorted(user_events, key=lambda x: x.timestamp, reverse=True)[:50]
    ])
    
    st.dataframe(df_transactions, use_container_width=True, hide_index=True)

else:
    st.warning("No billing data available for the selected user and period.")

st.markdown("---")
st.subheader("👥 All Users Billing Comparison")

all_user_costs = generator.aggregate_by_dimension(
    [e for e in events if e.timestamp >= cutoff_date], 
    "user"
)

if all_user_costs:
    df_all_users = pd.DataFrame([
        {
            "User ID": user,
            "Total Cost (USD)": f"${cost:.4f}",
            "% of Total": f"{(cost/sum(all_user_costs.values()))*100:.1f}%",
            "Requests": len([e for e in events if e.timestamp >= cutoff_date and e.user_id == user])
        }
        for user, cost in sorted(all_user_costs.items(), key=lambda x: x[1], reverse=True)
    ])
    
    col1, col2 = st.columns([2, 1])
    
    with col1:
        fig = px.bar(
            df_all_users, x="User ID", y=[float(x.replace("$", "")) for x in df_all_users["Total Cost (USD)"]],
            title="Cost Comparison Across Users",
            labels={"y": "Cost (USD)"}
        )
        fig.update_layout(height=400, showlegend=False)
        st.plotly_chart(fig, use_container_width=True)
    
    with col2:
        st.dataframe(df_all_users, use_container_width=True, hide_index=True)
