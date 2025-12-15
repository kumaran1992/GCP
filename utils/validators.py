from datetime import datetime
from typing import List, Dict, Any, Optional, Set
from models.schemas import (
    CostEvent,
    BillingRecord,
    ValidationAlert,
    AlertSeverity,
    AgentType
)


class BillingValidator:
    
    def __init__(self):
        self.validation_errors: List[ValidationAlert] = []
        self.processed_events: Set[str] = set()
    
    def validate_token_counts(
        self,
        events: List[CostEvent],
        provider_usage: Optional[Dict[str, int]] = None
    ) -> List[ValidationAlert]:
        alerts = []
        
        for event in events:
            if not event.token_usage:
                continue
            
            computed = event.token_usage.prompt_tokens + event.token_usage.completion_tokens
            reported = event.token_usage.total_tokens
            
            if computed != reported:
                alerts.append(ValidationAlert(
                    severity=AlertSeverity.WARNING,
                    alert_type="token_mismatch",
                    message=f"Token count mismatch in event {event.event_id[:8]}: computed {computed} != reported {reported}",
                    trace_id=event.trace_id,
                    user_id=event.user_id,
                    details={
                        "prompt_tokens": event.token_usage.prompt_tokens,
                        "completion_tokens": event.token_usage.completion_tokens,
                        "computed_total": computed,
                        "reported_total": reported
                    }
                ))
        
        if provider_usage:
            total_tracked = sum(
                e.token_usage.total_tokens for e in events 
                if e.token_usage
            )
            provider_total = sum(provider_usage.values())
            
            discrepancy = abs(total_tracked - provider_total) / max(provider_total, 1)
            if discrepancy > 0.05:
                alerts.append(ValidationAlert(
                    severity=AlertSeverity.CRITICAL,
                    alert_type="provider_discrepancy",
                    message=f"Token usage discrepancy with provider: tracked {total_tracked} vs provider {provider_total}",
                    details={
                        "tracked_total": total_tracked,
                        "provider_total": provider_total,
                        "discrepancy_percent": round(discrepancy * 100, 2)
                    }
                ))
        
        return alerts
    
    def validate_trace_completeness(
        self,
        events: List[CostEvent]
    ) -> List[ValidationAlert]:
        alerts = []
        
        trace_events: Dict[str, List[CostEvent]] = {}
        for event in events:
            if event.trace_id not in trace_events:
                trace_events[event.trace_id] = []
            trace_events[event.trace_id].append(event)
        
        for trace_id, trace_evts in trace_events.items():
            has_coordinator = any(e.agent_type == AgentType.COORDINATOR for e in trace_evts)
            
            if not has_coordinator:
                alerts.append(ValidationAlert(
                    severity=AlertSeverity.WARNING,
                    alert_type="missing_coordinator",
                    message=f"Trace {trace_id[:8]} missing coordinator event",
                    trace_id=trace_id,
                    details={"agents_present": [e.agent_type.value for e in trace_evts]}
                ))
            
            coordinator_events = [e for e in trace_evts if e.agent_type == AgentType.COORDINATOR]
            child_events = [e for e in trace_evts if e.parent_span_id is not None]
            
            if coordinator_events and child_events:
                coordinator_span_ids = {e.span_id for e in coordinator_events}
                orphan_children = [e for e in child_events if e.parent_span_id not in coordinator_span_ids]
                
                if orphan_children:
                    alerts.append(ValidationAlert(
                        severity=AlertSeverity.WARNING,
                        alert_type="orphan_spans",
                        message=f"Trace {trace_id[:8]} has {len(orphan_children)} orphan spans",
                        trace_id=trace_id,
                        details={"orphan_count": len(orphan_children)}
                    ))
        
        return alerts
    
    def detect_missing_events(
        self,
        events: List[CostEvent],
        expected_trace_ids: Optional[Set[str]] = None
    ) -> List[ValidationAlert]:
        alerts = []
        
        trace_spans: Dict[str, Set[str]] = {}
        for event in events:
            if event.trace_id not in trace_spans:
                trace_spans[event.trace_id] = set()
            trace_spans[event.trace_id].add(event.span_id)
        
        for trace_id, spans in trace_spans.items():
            if len(spans) == 0:
                alerts.append(ValidationAlert(
                    severity=AlertSeverity.CRITICAL,
                    alert_type="missing_spans",
                    message=f"Trace {trace_id[:8]} has no spans",
                    trace_id=trace_id
                ))
        
        if expected_trace_ids:
            missing = expected_trace_ids - set(trace_spans.keys())
            for trace_id in list(missing)[:5]:
                alerts.append(ValidationAlert(
                    severity=AlertSeverity.WARNING,
                    alert_type="missing_trace",
                    message=f"Expected trace {trace_id[:8]} not found in events",
                    trace_id=trace_id
                ))
        
        return alerts
    
    def detect_duplicate_events(
        self,
        events: List[CostEvent]
    ) -> List[ValidationAlert]:
        alerts = []
        seen_events: Dict[str, CostEvent] = {}
        
        for event in events:
            if event.event_id in seen_events:
                alerts.append(ValidationAlert(
                    severity=AlertSeverity.WARNING,
                    alert_type="duplicate_event",
                    message=f"Duplicate event ID detected: {event.event_id[:8]}",
                    trace_id=event.trace_id,
                    user_id=event.user_id,
                    details={
                        "original_timestamp": seen_events[event.event_id].timestamp.isoformat(),
                        "duplicate_timestamp": event.timestamp.isoformat()
                    }
                ))
            else:
                seen_events[event.event_id] = event
        
        return alerts
    
    def validate_retry_billing(
        self,
        events: List[CostEvent]
    ) -> List[ValidationAlert]:
        alerts = []
        
        trace_retries: Dict[str, List[CostEvent]] = {}
        for event in events:
            if event.retry_count > 0:
                if event.trace_id not in trace_retries:
                    trace_retries[event.trace_id] = []
                trace_retries[event.trace_id].append(event)
        
        for trace_id, retry_events in trace_retries.items():
            total_retries = sum(e.retry_count for e in retry_events)
            unique_spans = len(set(e.span_id for e in retry_events))
            
            if total_retries > unique_spans * 3:
                alerts.append(ValidationAlert(
                    severity=AlertSeverity.WARNING,
                    alert_type="excessive_retries",
                    message=f"Trace {trace_id[:8]} has excessive retries ({total_retries}), check for potential double-counting",
                    trace_id=trace_id,
                    details={
                        "total_retries": total_retries,
                        "unique_spans": unique_spans
                    }
                ))
        
        return alerts
    
    def validate_per_request_billing(
        self,
        events: List[CostEvent]
    ) -> List[ValidationAlert]:
        alerts = []
        
        trace_costs: Dict[str, Dict[str, Any]] = {}
        for event in events:
            if event.trace_id not in trace_costs:
                trace_costs[event.trace_id] = {
                    "user_id": event.user_id,
                    "agent_costs": {},
                    "total_cost": 0.0
                }
            
            cost = event.gcp_cost_usd
            if event.token_usage and event.model_info:
                pricing = {
                    "gemini-1.5-pro": 0.00125,
                    "gemini-1.5-flash": 0.000075,
                    "gemini-1.0-pro": 0.0005,
                    "text-bison": 0.0005
                }
                cost += (event.token_usage.total_tokens / 1000) * pricing.get(event.model_info.model_name, 0.001)
            
            agent = event.agent_type.value
            trace_costs[event.trace_id]["agent_costs"][agent] = \
                trace_costs[event.trace_id]["agent_costs"].get(agent, 0) + cost
            trace_costs[event.trace_id]["total_cost"] += cost
        
        for trace_id, data in trace_costs.items():
            sum_agent_costs = sum(data["agent_costs"].values())
            if abs(sum_agent_costs - data["total_cost"]) > 0.0001:
                alerts.append(ValidationAlert(
                    severity=AlertSeverity.WARNING,
                    alert_type="cost_aggregation_mismatch",
                    message=f"Trace {trace_id[:8]}: agent costs sum {sum_agent_costs:.6f} != total {data['total_cost']:.6f}",
                    trace_id=trace_id,
                    user_id=data["user_id"]
                ))
        
        return alerts
    
    def validate_billing_record(
        self,
        record: BillingRecord,
        events: List[CostEvent]
    ) -> List[ValidationAlert]:
        alerts = []
        
        trace_events = [e for e in events if e.trace_id == record.trace_id]
        
        if len(trace_events) != record.cost_events_count:
            alerts.append(ValidationAlert(
                severity=AlertSeverity.WARNING,
                alert_type="event_count_mismatch",
                message=f"Billing record event count mismatch: {record.cost_events_count} vs {len(trace_events)} actual",
                trace_id=record.trace_id,
                user_id=record.user_id
            ))
        
        calculated_tokens = sum(
            e.token_usage.total_tokens for e in trace_events 
            if e.token_usage
        )
        if abs(calculated_tokens - record.total_tokens) > 10:
            alerts.append(ValidationAlert(
                severity=AlertSeverity.WARNING,
                alert_type="token_total_mismatch",
                message=f"Token total mismatch in billing record: {record.total_tokens} vs {calculated_tokens}",
                trace_id=record.trace_id,
                details={
                    "recorded_tokens": record.total_tokens,
                    "calculated_tokens": calculated_tokens
                }
            ))
        
        return alerts
    
    def run_all_validations(
        self,
        events: List[CostEvent],
        billing_records: Optional[List[BillingRecord]] = None
    ) -> Dict[str, Any]:
        all_alerts = []
        
        all_alerts.extend(self.validate_token_counts(events))
        all_alerts.extend(self.detect_duplicate_events(events))
        all_alerts.extend(self.detect_missing_events(events))
        all_alerts.extend(self.validate_retry_billing(events))
        all_alerts.extend(self.validate_trace_completeness(events))
        all_alerts.extend(self.validate_per_request_billing(events))
        
        if billing_records:
            for record in billing_records:
                all_alerts.extend(self.validate_billing_record(record, events))
        
        self.validation_errors.extend(all_alerts)
        
        return {
            "total_alerts": len(all_alerts),
            "critical": len([a for a in all_alerts if a.severity == AlertSeverity.CRITICAL]),
            "warning": len([a for a in all_alerts if a.severity == AlertSeverity.WARNING]),
            "info": len([a for a in all_alerts if a.severity == AlertSeverity.INFO]),
            "alerts": [a.model_dump() for a in all_alerts]
        }
