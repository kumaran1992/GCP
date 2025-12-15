from datetime import datetime
from typing import Any, Dict, List, Optional
import uuid
import statistics

from agents.base import BaseAgent
from models.schemas import (
    AgentType,
    CostEvent,
    TokenUsage,
    ModelInfo,
    AgentMetrics
)


class ResourceMonitoringAgent(BaseAgent):
    
    def __init__(self):
        super().__init__(AgentType.RESOURCE_MONITORING)
        self.resource_snapshots: List[Dict[str, Any]] = []
        self.latency_records: Dict[str, List[float]] = {}
        self.error_records: List[Dict[str, Any]] = []
        self.concurrency_tracker: Dict[str, int] = {}
    
    def track_latency(
        self,
        agent_type: AgentType,
        latency_ms: float
    ) -> None:
        key = agent_type.value
        if key not in self.latency_records:
            self.latency_records[key] = []
        self.latency_records[key].append(latency_ms)
    
    def track_error(
        self,
        trace_id: str,
        agent_type: AgentType,
        error_type: str,
        retry_count: int,
        fallback_used: bool
    ) -> None:
        self.error_records.append({
            "timestamp": datetime.utcnow().isoformat(),
            "trace_id": trace_id,
            "agent_type": agent_type.value,
            "error_type": error_type,
            "retry_count": retry_count,
            "fallback_used": fallback_used
        })
    
    def update_concurrency(
        self,
        agent_type: AgentType,
        delta: int
    ) -> int:
        key = agent_type.value
        self.concurrency_tracker[key] = self.concurrency_tracker.get(key, 0) + delta
        return self.concurrency_tracker[key]
    
    def calculate_latency_percentiles(
        self,
        agent_type: AgentType
    ) -> Dict[str, float]:
        key = agent_type.value
        latencies = self.latency_records.get(key, [])
        
        if not latencies:
            return {"p50": 0.0, "p95": 0.0, "p99": 0.0, "avg": 0.0}
        
        sorted_latencies = sorted(latencies)
        n = len(sorted_latencies)
        
        return {
            "p50": sorted_latencies[int(n * 0.5)] if n > 0 else 0.0,
            "p95": sorted_latencies[int(n * 0.95)] if n > 1 else sorted_latencies[-1],
            "p99": sorted_latencies[int(n * 0.99)] if n > 1 else sorted_latencies[-1],
            "avg": statistics.mean(latencies),
            "min": min(latencies),
            "max": max(latencies)
        }
    
    def get_error_rate(
        self,
        agent_type: Optional[AgentType] = None,
        window_minutes: int = 60
    ) -> float:
        cutoff = datetime.utcnow().timestamp() - (window_minutes * 60)
        
        relevant_errors = [
            e for e in self.error_records
            if datetime.fromisoformat(e["timestamp"]).timestamp() > cutoff
        ]
        
        if agent_type:
            relevant_errors = [
                e for e in relevant_errors
                if e["agent_type"] == agent_type.value
            ]
        
        key = agent_type.value if agent_type else "all"
        total_requests = len(self.latency_records.get(key, [])) or 1
        
        return len(relevant_errors) / total_requests
    
    def capture_resource_snapshot(self) -> Dict[str, Any]:
        snapshot = {
            "timestamp": datetime.utcnow().isoformat(),
            "agents": {}
        }
        
        for agent_type in AgentType:
            key = agent_type.value
            latency_data = self.calculate_latency_percentiles(agent_type)
            
            snapshot["agents"][key] = {
                "latency": latency_data,
                "concurrency": self.concurrency_tracker.get(key, 0),
                "request_count": len(self.latency_records.get(key, [])),
                "error_count": len([
                    e for e in self.error_records
                    if e["agent_type"] == key
                ])
            }
        
        self.resource_snapshots.append(snapshot)
        return snapshot
    
    def analyze_model_usage(
        self,
        cost_events: List[CostEvent]
    ) -> Dict[str, Any]:
        model_usage: Dict[str, Dict[str, Any]] = {}
        
        for event in cost_events:
            if not event.model_info:
                continue
            
            model = event.model_info.model_name
            if model not in model_usage:
                model_usage[model] = {
                    "call_count": 0,
                    "total_tokens": 0,
                    "avg_latency_ms": 0.0,
                    "latencies": [],
                    "error_count": 0
                }
            
            model_usage[model]["call_count"] += 1
            model_usage[model]["latencies"].append(event.latency_ms)
            
            if event.token_usage:
                model_usage[model]["total_tokens"] += event.token_usage.total_tokens
            
            if event.error_type:
                model_usage[model]["error_count"] += 1
        
        for model, data in model_usage.items():
            if data["latencies"]:
                data["avg_latency_ms"] = statistics.mean(data["latencies"])
            del data["latencies"]
        
        return model_usage
    
    def analyze_tool_usage(
        self,
        cost_events: List[CostEvent]
    ) -> Dict[str, Any]:
        tool_usage: Dict[str, Dict[str, Any]] = {}
        
        for event in cost_events:
            for tool_call in event.tool_calls:
                tool_name = tool_call.get("name", "unknown")
                if tool_name not in tool_usage:
                    tool_usage[tool_name] = {
                        "call_count": 0,
                        "total_latency_ms": 0.0,
                        "error_count": 0
                    }
                
                tool_usage[tool_name]["call_count"] += 1
                tool_usage[tool_name]["total_latency_ms"] += tool_call.get("latency_ms", 0.0)
                if tool_call.get("error"):
                    tool_usage[tool_name]["error_count"] += 1
        
        for tool, data in tool_usage.items():
            if data["call_count"] > 0:
                data["avg_latency_ms"] = data["total_latency_ms"] / data["call_count"]
        
        return tool_usage
    
    def process(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        trace_id = input_data.get("trace_id", str(uuid.uuid4()))
        user_id = input_data.get("user_id", "unknown")
        request_id = input_data.get("request_id", str(uuid.uuid4()))
        cost_events = input_data.get("cost_events", [])
        
        span = self.start_span(
            operation_name="monitor_resources",
            trace_id=trace_id,
            user_id=user_id,
            request_id=request_id
        )
        
        start_time = datetime.utcnow()
        
        for event in cost_events:
            self.track_latency(event.agent_type, event.latency_ms)
            if event.error_type:
                self.track_error(
                    trace_id=event.trace_id,
                    agent_type=event.agent_type,
                    error_type=event.error_type,
                    retry_count=event.retry_count,
                    fallback_used=event.fallback_used
                )
        
        snapshot = self.capture_resource_snapshot()
        model_usage = self.analyze_model_usage(cost_events)
        tool_usage = self.analyze_tool_usage(cost_events)
        
        latency = (datetime.utcnow() - start_time).total_seconds() * 1000
        
        self.log_cost_event(
            trace_id=trace_id,
            span_id=span.span_id,
            user_id=user_id,
            request_id=request_id,
            latency_ms=latency,
            metadata={"snapshot_id": len(self.resource_snapshots)}
        )
        
        self.end_span(span.span_id)
        
        return {
            "trace_id": trace_id,
            "resource_snapshot": snapshot,
            "model_usage": model_usage,
            "tool_usage": tool_usage,
            "total_errors": len(self.error_records)
        }
    
    def get_metrics(self) -> Dict[str, Any]:
        return {
            "agent_type": self.agent_type.value,
            "total_snapshots": len(self.resource_snapshots),
            "total_errors_tracked": len(self.error_records),
            "agents_monitored": len(self.latency_records),
            "cost_events_logged": len(self.cost_events)
        }
