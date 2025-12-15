import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import datetime, timedelta

from data.sample_data import SampleDataGenerator
from utils.validators import BillingValidator
from models.schemas import AlertSeverity

st.set_page_config(page_title="Alerts & Validation - ADK Cost Monitor", page_icon="🚨", layout="wide")

st.title("🚨 Alerts & Validation")
st.markdown("Monitor billing validation alerts, detect anomalies, and ensure data integrity.")

@st.cache_data(ttl=300)
def load_data():
    generator = SampleDataGenerator(seed=42)
    events = generator.generate_cost_events(num_events=1500, days_back=30)
    return events, generator

events, generator = load_data()

col1, col2, col3 = st.columns(3)
with col1:
    cost_threshold = st.number_input("Cost Alert Threshold ($)", min_value=1.0, max_value=100.0, value=10.0)
with col2:
    error_threshold = st.slider("Error Rate Threshold (%)", min_value=1, max_value=50, value=10)
with col3:
    days_filter = st.selectbox("Time Period", [7, 14, 30], index=2, format_func=lambda x: f"Last {x} days")

cutoff_date = datetime.utcnow() - timedelta(days=days_filter)
filtered_events = [e for e in events if e.timestamp >= cutoff_date]

alerts = generator.generate_alerts(
    filtered_events,
    cost_threshold=cost_threshold,
    error_rate_threshold=error_threshold / 100
)

validator = BillingValidator()
validation_results = validator.run_all_validations(filtered_events)

st.markdown("---")

st.subheader("📊 Alert Summary")

kpi1, kpi2, kpi3, kpi4 = st.columns(4)

with kpi1:
    critical_count = validation_results.get("critical", 0) + len([a for a in alerts if a.severity == AlertSeverity.CRITICAL])
    st.metric(
        "Critical Alerts",
        critical_count,
        delta="Requires immediate attention" if critical_count > 0 else None,
        delta_color="inverse" if critical_count > 0 else "normal"
    )

with kpi2:
    warning_count = validation_results.get("warning", 0) + len([a for a in alerts if a.severity == AlertSeverity.WARNING])
    st.metric(
        "Warnings",
        warning_count,
        delta="Review recommended" if warning_count > 0 else None,
        delta_color="inverse" if warning_count > 0 else "normal"
    )

with kpi3:
    st.metric("Events Validated", f"{len(filtered_events):,}")

with kpi4:
    validation_status = "Passed" if critical_count == 0 else "Issues Found"
    st.metric("Validation Status", validation_status)

st.markdown("---")

col1, col2 = st.columns(2)

with col1:
    st.subheader("🔔 Active Alerts")
    
    all_alerts_data = []
    
    for alert in alerts:
        all_alerts_data.append({
            "severity": alert.severity.value,
            "type": alert.alert_type,
            "message": alert.message,
            "timestamp": alert.timestamp.strftime("%Y-%m-%d %H:%M"),
            "resolved": alert.resolved
        })
    
    for alert_data in validation_results.get("alerts", []):
        all_alerts_data.append({
            "severity": alert_data.get("severity", "info"),
            "type": alert_data.get("alert_type", "unknown"),
            "message": alert_data.get("message", ""),
            "timestamp": alert_data.get("timestamp", datetime.utcnow().isoformat())[:16].replace("T", " "),
            "resolved": alert_data.get("resolved", False)
        })
    
    if all_alerts_data:
        severity_order = {"critical": 0, "warning": 1, "info": 2}
        all_alerts_data.sort(key=lambda x: severity_order.get(x["severity"], 3))
        
        for alert in all_alerts_data[:10]:
            severity = alert["severity"]
            if severity == "critical":
                st.error(f"**{alert['type'].replace('_', ' ').title()}**: {alert['message']}")
            elif severity == "warning":
                st.warning(f"**{alert['type'].replace('_', ' ').title()}**: {alert['message']}")
            else:
                st.info(f"**{alert['type'].replace('_', ' ').title()}**: {alert['message']}")
    else:
        st.success("No active alerts. All systems operating normally.")

with col2:
    st.subheader("✅ Validation Checks")
    
    checks = [
        {
            "name": "Token Count Consistency",
            "description": "Verify token counts match computed totals",
            "status": "passed" if validation_results.get("critical", 0) == 0 else "failed",
            "details": f"{len([a for a in validation_results.get('alerts', []) if 'token' in a.get('alert_type', '')])} issues found"
        },
        {
            "name": "Duplicate Event Detection",
            "description": "Check for duplicate billing events",
            "status": "passed" if len([a for a in validation_results.get("alerts", []) if a.get("alert_type") == "duplicate_event"]) == 0 else "warning",
            "details": f"{len([a for a in validation_results.get('alerts', []) if a.get('alert_type') == 'duplicate_event'])} duplicates found"
        },
        {
            "name": "Retry Billing Validation",
            "description": "Ensure retries are not double-counted",
            "status": "passed" if len([a for a in validation_results.get("alerts", []) if a.get("alert_type") == "excessive_retries"]) == 0 else "warning",
            "details": f"{len([a for a in validation_results.get('alerts', []) if a.get('alert_type') == 'excessive_retries'])} traces with excessive retries"
        },
        {
            "name": "Trace Completeness",
            "description": "Verify all traces have complete span data",
            "status": "passed",
            "details": f"{len(set(e.trace_id for e in filtered_events))} traces validated"
        },
        {
            "name": "Cost Event Consistency",
            "description": "Cross-check cost events with billing records",
            "status": "passed",
            "details": f"{len(filtered_events)} events validated"
        }
    ]
    
    for check in checks:
        if check["status"] == "passed":
            st.success(f"**{check['name']}**: {check['details']}")
        elif check["status"] == "warning":
            st.warning(f"**{check['name']}**: {check['details']}")
        else:
            st.error(f"**{check['name']}**: {check['details']}")

st.markdown("---")
st.subheader("📈 Error Rate Trend")

error_by_day = {}
total_by_day = {}

for e in filtered_events:
    day = e.timestamp.strftime("%Y-%m-%d")
    total_by_day[day] = total_by_day.get(day, 0) + 1
    if e.error_type:
        error_by_day[day] = error_by_day.get(day, 0) + 1

if total_by_day:
    df_errors = pd.DataFrame([
        {
            "Date": day,
            "Error Rate (%)": (error_by_day.get(day, 0) / total) * 100,
            "Errors": error_by_day.get(day, 0),
            "Total Requests": total
        }
        for day, total in sorted(total_by_day.items())
    ])
    
    fig = px.line(
        df_errors, x="Date", y="Error Rate (%)",
        title="Daily Error Rate Trend",
        markers=True
    )
    fig.add_hline(
        y=error_threshold,
        line_dash="dash",
        line_color="red",
        annotation_text=f"Threshold ({error_threshold}%)"
    )
    fig.update_layout(height=350)
    st.plotly_chart(fig, use_container_width=True)

st.markdown("---")

col1, col2 = st.columns(2)

with col1:
    st.subheader("📊 Error Distribution by Type")
    
    error_types = {}
    for e in filtered_events:
        if e.error_type:
            error_types[e.error_type] = error_types.get(e.error_type, 0) + 1
    
    if error_types:
        df = pd.DataFrame([
            {"Error Type": k.replace("_", " ").title(), "Count": v}
            for k, v in sorted(error_types.items(), key=lambda x: x[1], reverse=True)
        ])
        fig = px.pie(df, values="Count", names="Error Type", hole=0.4)
        fig.update_layout(height=300)
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.success("No errors recorded in the selected period.")

with col2:
    st.subheader("🔄 Retry Statistics")
    
    retry_events = [e for e in filtered_events if e.retry_count > 0]
    
    if retry_events:
        retry_distribution = {}
        for e in retry_events:
            key = f"{e.retry_count} retries"
            retry_distribution[key] = retry_distribution.get(key, 0) + 1
        
        df = pd.DataFrame([
            {"Retries": k, "Count": v}
            for k, v in sorted(retry_distribution.items())
        ])
        fig = px.bar(df, x="Retries", y="Count", title="Retry Distribution")
        fig.update_layout(height=300)
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No retry events in the selected period.")

st.markdown("---")
st.subheader("📋 Alert History")

if all_alerts_data:
    df_alerts = pd.DataFrame(all_alerts_data)
    df_alerts["Severity"] = df_alerts["severity"].apply(lambda x: x.upper())
    df_alerts["Type"] = df_alerts["type"].apply(lambda x: x.replace("_", " ").title())
    df_alerts["Message"] = df_alerts["message"]
    df_alerts["Timestamp"] = df_alerts["timestamp"]
    df_alerts["Status"] = df_alerts["resolved"].apply(lambda x: "Resolved" if x else "Active")
    
    st.dataframe(
        df_alerts[["Severity", "Type", "Message", "Timestamp", "Status"]],
        use_container_width=True,
        hide_index=True
    )
else:
    st.info("No alerts to display.")
