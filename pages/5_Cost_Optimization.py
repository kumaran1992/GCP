import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta

from data.sample_data import SampleDataGenerator
from utils.cost_optimizer import CostOptimizer

st.set_page_config(page_title="Cost Optimization - ADK Cost Monitor", page_icon="💡", layout="wide")

st.title("💡 Cost Optimization Recommendations")
st.markdown("AI-powered recommendations to reduce costs while maintaining quality and reliability.")

@st.cache_data(ttl=300)
def load_data():
    generator = SampleDataGenerator(seed=42)
    events = generator.generate_cost_events(num_events=1500, days_back=30)
    return events, generator

events, generator = load_data()

days_filter = st.selectbox("Analysis Period", [7, 14, 30], index=2, format_func=lambda x: f"Last {x} days")

cutoff_date = datetime.utcnow() - timedelta(days=days_filter)
filtered_events = [e for e in events if e.timestamp >= cutoff_date]

optimizer = CostOptimizer()
recommendations = optimizer.generate_all_recommendations(filtered_events)
summary = optimizer.get_optimization_summary(filtered_events)

total_current_cost = sum(
    (e.token_usage.total_tokens / 1000) * 0.001 + e.gcp_cost_usd
    for e in filtered_events if e.token_usage
)

st.markdown("---")

st.subheader("📊 Optimization Overview")

kpi1, kpi2, kpi3, kpi4 = st.columns(4)

with kpi1:
    st.metric(
        "Current Period Cost",
        f"${total_current_cost:.2f}"
    )

with kpi2:
    st.metric(
        "Potential Savings",
        f"${summary.get('total_potential_savings_usd', 0):.2f}",
        delta=f"{summary.get('avg_savings_percent', 0):.0f}% reduction"
    )

with kpi3:
    st.metric(
        "Recommendations",
        summary.get("total_recommendations", 0),
        delta=f"{summary.get('high_priority_count', 0)} high priority"
    )

with kpi4:
    st.metric(
        "Quick Wins",
        summary.get("low_effort_count", 0),
        delta="Low effort, high impact"
    )

st.markdown("---")

col1, col2 = st.columns([2, 1])

with col1:
    st.subheader("🎯 Potential Savings Breakdown")
    
    if recommendations:
        savings_data = [
            {"Category": r.category.replace("_", " ").title(), "Potential Savings": r.estimated_savings_usd}
            for r in recommendations if r.estimated_savings_usd > 0
        ]
        
        if savings_data:
            df = pd.DataFrame(savings_data)
            fig = px.bar(
                df, x="Category", y="Potential Savings",
                title="Estimated Savings by Category",
                color="Potential Savings",
                color_continuous_scale="Greens"
            )
            fig.update_layout(height=350, showlegend=False)
            st.plotly_chart(fig, use_container_width=True)

with col2:
    st.subheader("📈 Savings by Category")
    by_category = summary.get("recommendations_by_category", {})
    if by_category:
        df = pd.DataFrame([
            {"Category": k.replace("_", " ").title(), "Count": v}
            for k, v in by_category.items()
        ])
        fig = px.pie(df, values="Count", names="Category", hole=0.4)
        fig.update_layout(height=350)
        st.plotly_chart(fig, use_container_width=True)

st.markdown("---")

st.subheader("📋 Detailed Recommendations")

priority_filter = st.multiselect(
    "Filter by Priority",
    options=[1, 2, 3, 4, 5, 6],
    default=[1, 2, 3],
    format_func=lambda x: f"Priority {x}" + (" (High)" if x <= 2 else " (Medium)" if x <= 4 else " (Low)")
)

effort_filter = st.multiselect(
    "Filter by Effort",
    options=["low", "medium", "high"],
    default=["low", "medium", "high"],
    format_func=lambda x: x.title()
)

filtered_recs = [
    r for r in recommendations
    if r.priority in priority_filter and r.implementation_effort in effort_filter
]

for i, rec in enumerate(filtered_recs):
    priority_emoji = "🔴" if rec.priority <= 2 else "🟡" if rec.priority <= 4 else "🟢"
    effort_badge = "🚀 Quick Win" if rec.implementation_effort == "low" else "⚙️ Medium Effort" if rec.implementation_effort == "medium" else "🔧 High Effort"
    
    with st.expander(f"{priority_emoji} {rec.title} | {effort_badge} | Save ${rec.estimated_savings_usd:.2f}"):
        col1, col2, col3 = st.columns([2, 1, 1])
        
        with col1:
            st.markdown(f"**Category:** {rec.category.replace('_', ' ').title()}")
            st.markdown(f"**Description:** {rec.description}")
        
        with col2:
            st.metric("Est. Savings", f"${rec.estimated_savings_usd:.2f}")
        
        with col3:
            st.metric("Savings %", f"{rec.estimated_savings_percent:.0f}%")
        
        if rec.affected_models:
            st.markdown(f"**Affected Models:** {', '.join(rec.affected_models)}")
        
        if rec.affected_agents:
            st.markdown(f"**Affected Agents:** {', '.join(a.value for a in rec.affected_agents)}")
        
        if rec.action_items:
            st.markdown("**Action Items:**")
            for item in rec.action_items:
                st.markdown(f"- {item}")

st.markdown("---")

st.subheader("📊 Cost Optimization Strategies")

tab1, tab2, tab3, tab4 = st.tabs(["Model Selection", "Caching", "Token Optimization", "Batching"])

with tab1:
    st.markdown("### Intelligent Model Routing")
    st.markdown("""
    Route queries to the most cost-effective model based on complexity:
    
    | Query Type | Recommended Model | Cost/1K Tokens |
    |------------|------------------|----------------|
    | Simple Q&A | gemini-1.5-flash | $0.000075 |
    | Complex Analysis | gemini-1.5-pro | $0.00125 |
    | Code Generation | gemini-1.5-pro | $0.00125 |
    | Summarization | gemini-1.5-flash | $0.000075 |
    """)
    
    model_costs = generator.aggregate_by_dimension(filtered_events, "model")
    if model_costs:
        df = pd.DataFrame([
            {"Model": k, "Current Cost": v, "Optimized Cost": v * 0.6}
            for k, v in model_costs.items()
        ])
        fig = go.Figure(data=[
            go.Bar(name="Current Cost", x=df["Model"], y=df["Current Cost"]),
            go.Bar(name="Optimized Cost", x=df["Model"], y=df["Optimized Cost"])
        ])
        fig.update_layout(barmode="group", title="Current vs Optimized Cost by Model", height=350)
        st.plotly_chart(fig, use_container_width=True)

with tab2:
    st.markdown("### Response Caching Strategy")
    st.markdown("""
    Implement semantic caching to avoid redundant model calls:
    
    - **Cache Key Generation**: Use embedding similarity for semantic matching
    - **TTL Strategy**: 1 hour for dynamic content, 24 hours for static
    - **Invalidation**: Trigger on data updates or user feedback
    - **Expected Hit Rate**: 20-30% based on query patterns
    """)
    
    cache_impact = pd.DataFrame({
        "Scenario": ["No Cache", "Basic Cache (15%)", "Semantic Cache (25%)", "Optimized Cache (35%)"],
        "Cost Reduction": [0, 15, 25, 35],
        "Latency Improvement": [0, 20, 35, 50]
    })
    
    fig = go.Figure(data=[
        go.Bar(name="Cost Reduction %", x=cache_impact["Scenario"], y=cache_impact["Cost Reduction"]),
        go.Bar(name="Latency Improvement %", x=cache_impact["Scenario"], y=cache_impact["Latency Improvement"])
    ])
    fig.update_layout(barmode="group", title="Caching Impact Analysis", height=350)
    st.plotly_chart(fig, use_container_width=True)

with tab3:
    st.markdown("### Token Optimization Techniques")
    st.markdown("""
    Reduce token usage while maintaining quality:
    
    1. **Prompt Compression**: Streamline system prompts by 20-30%
    2. **Output Limits**: Set appropriate max_tokens per task type
    3. **Structured Outputs**: Use JSON format for concise responses
    4. **Context Truncation**: Summarize long contexts before processing
    """)
    
    avg_prompt = sum(e.token_usage.prompt_tokens for e in filtered_events if e.token_usage) / len(filtered_events)
    avg_completion = sum(e.token_usage.completion_tokens for e in filtered_events if e.token_usage) / len(filtered_events)
    
    token_data = pd.DataFrame({
        "Type": ["Current Prompt", "Optimized Prompt", "Current Completion", "Optimized Completion"],
        "Tokens": [avg_prompt, avg_prompt * 0.75, avg_completion, avg_completion * 0.85]
    })
    
    fig = px.bar(token_data, x="Type", y="Tokens", color="Type", title="Token Usage: Current vs Optimized")
    fig.update_layout(height=350, showlegend=False)
    st.plotly_chart(fig, use_container_width=True)

with tab4:
    st.markdown("### Request Batching & Concurrency")
    st.markdown("""
    Optimize throughput and reduce overhead:
    
    - **Batch Similar Requests**: Group semantically similar queries
    - **Adaptive Concurrency**: Adjust based on API response times
    - **Queue Management**: Prioritize time-sensitive requests
    - **Rate Limit Optimization**: Stay under limits to avoid retries
    """)
    
    hourly = {}
    for e in filtered_events:
        hour = e.timestamp.hour
        hourly[hour] = hourly.get(hour, 0) + 1
    
    df = pd.DataFrame([
        {"Hour": h, "Requests": c} for h, c in sorted(hourly.items())
    ])
    
    fig = px.bar(df, x="Hour", y="Requests", title="Request Distribution by Hour (Batching Opportunities)")
    fig.update_layout(height=350)
    st.plotly_chart(fig, use_container_width=True)

st.markdown("---")

st.subheader("📥 Export Recommendations")

if st.button("Generate Optimization Report"):
    report_data = []
    for rec in recommendations:
        report_data.append({
            "Priority": rec.priority,
            "Category": rec.category,
            "Title": rec.title,
            "Description": rec.description,
            "Estimated Savings (USD)": rec.estimated_savings_usd,
            "Estimated Savings (%)": rec.estimated_savings_percent,
            "Implementation Effort": rec.implementation_effort,
            "Action Items": "; ".join(rec.action_items)
        })
    
    df_report = pd.DataFrame(report_data)
    
    csv = df_report.to_csv(index=False)
    st.download_button(
        label="Download CSV Report",
        data=csv,
        file_name=f"cost_optimization_report_{datetime.utcnow().strftime('%Y%m%d')}.csv",
        mime="text/csv"
    )
    
    st.success("Report generated successfully!")
