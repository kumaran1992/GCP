from datetime import datetime
from typing import Any, Dict, List, Optional
import uuid

from agents.base import BaseAgent
from models.schemas import (
    AgentType,
    CostEvent,
    TokenUsage,
    ModelInfo,
    GCPService
)


MODEL_PRICING = {
    "gemini-1.5-pro": {"input": 0.00125, "output": 0.005},
    "gemini-1.5-flash": {"input": 0.000075, "output": 0.0003},
    "gemini-1.0-pro": {"input": 0.0005, "output": 0.0015},
    "text-bison": {"input": 0.0005, "output": 0.0005},
    "claude-3-opus": {"input": 0.015, "output": 0.075},
    "claude-3-sonnet": {"input": 0.003, "output": 0.015},
    "gpt-4-turbo": {"input": 0.01, "output": 0.03},
    "gpt-4o": {"input": 0.005, "output": 0.015},
}

GCP_SERVICE_RATES = {
    GCPService.VERTEX_AI: 0.0001,
    GCPService.CLOUD_RUN: 0.00002,
    GCPService.ARTIFACT_REGISTRY: 0.10,
    GCPService.AGENT_ENGINE: 0.0005,
    GCPService.CLOUD_STORAGE: 0.02,
    GCPService.BIGQUERY: 0.005,
}


class CostAnalysisAgent(BaseAgent):
    
    def __init__(self):
        super().__init__(AgentType.COST_ANALYSIS)
        self.cost_records: List[Dict[str, Any]] = []
        self.token_accounting: Dict[str, Dict[str, int]] = {}
    
    def calculate_token_cost(
        self,
        model_name: str,
        token_usage: TokenUsage
    ) -> float:
        pricing = MODEL_PRICING.get(model_name, {"input": 0.001, "output": 0.002})
        
        input_cost = (token_usage.prompt_tokens / 1000) * pricing["input"]
        output_cost = (token_usage.completion_tokens / 1000) * pricing["output"]
        
        return input_cost + output_cost
    
    def calculate_gcp_service_cost(
        self,
        service: GCPService,
        usage_units: float
    ) -> float:
        rate = GCP_SERVICE_RATES.get(service, 0.0001)
        return usage_units * rate
    
    def analyze_cost_event(self, event: CostEvent) -> Dict[str, Any]:
        analysis = {
            "event_id": event.event_id,
            "trace_id": event.trace_id,
            "user_id": event.user_id,
            "agent_type": event.agent_type.value,
            "timestamp": event.timestamp.isoformat(),
            "model_cost_usd": 0.0,
            "gcp_cost_usd": event.gcp_cost_usd,
            "total_cost_usd": 0.0
        }
        
        if event.model_info and event.token_usage:
            model_cost = self.calculate_token_cost(
                event.model_info.model_name,
                event.token_usage
            )
            analysis["model_cost_usd"] = model_cost
            analysis["token_details"] = {
                "prompt": event.token_usage.prompt_tokens,
                "completion": event.token_usage.completion_tokens,
                "total": event.token_usage.total_tokens,
                "model": event.model_info.model_name
            }
        
        analysis["total_cost_usd"] = analysis["model_cost_usd"] + analysis["gcp_cost_usd"]
        
        self.cost_records.append(analysis)
        return analysis
    
    def aggregate_costs_by_user(
        self,
        cost_events: List[CostEvent],
        user_id: str
    ) -> Dict[str, Any]:
        user_events = [e for e in cost_events if e.user_id == user_id]
        
        total_cost = 0.0
        total_tokens = 0
        cost_by_model: Dict[str, float] = {}
        cost_by_service: Dict[str, float] = {}
        
        for event in user_events:
            analysis = self.analyze_cost_event(event)
            total_cost += analysis["total_cost_usd"]
            
            if event.token_usage:
                total_tokens += event.token_usage.total_tokens
            
            if event.model_info:
                model = event.model_info.model_name
                cost_by_model[model] = cost_by_model.get(model, 0.0) + analysis["model_cost_usd"]
            
            if event.gcp_service:
                service = event.gcp_service.value
                cost_by_service[service] = cost_by_service.get(service, 0.0) + event.gcp_cost_usd
        
        return {
            "user_id": user_id,
            "total_cost_usd": total_cost,
            "total_tokens": total_tokens,
            "total_events": len(user_events),
            "cost_by_model": cost_by_model,
            "cost_by_service": cost_by_service
        }
    
    def aggregate_costs_by_agent(
        self,
        cost_events: List[CostEvent]
    ) -> Dict[str, Dict[str, Any]]:
        agent_costs: Dict[str, Dict[str, Any]] = {}
        
        for event in cost_events:
            agent = event.agent_type.value
            if agent not in agent_costs:
                agent_costs[agent] = {
                    "total_cost_usd": 0.0,
                    "total_tokens": 0,
                    "request_count": 0,
                    "avg_latency_ms": 0.0,
                    "latencies": []
                }
            
            analysis = self.analyze_cost_event(event)
            agent_costs[agent]["total_cost_usd"] += analysis["total_cost_usd"]
            agent_costs[agent]["request_count"] += 1
            agent_costs[agent]["latencies"].append(event.latency_ms)
            
            if event.token_usage:
                agent_costs[agent]["total_tokens"] += event.token_usage.total_tokens
        
        for agent, data in agent_costs.items():
            if data["latencies"]:
                data["avg_latency_ms"] = sum(data["latencies"]) / len(data["latencies"])
            del data["latencies"]
        
        return agent_costs
    
    def process(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        trace_id = input_data.get("trace_id", str(uuid.uuid4()))
        user_id = input_data.get("user_id", "unknown")
        request_id = input_data.get("request_id", str(uuid.uuid4()))
        cost_events = input_data.get("cost_events", [])
        
        span = self.start_span(
            operation_name="analyze_costs",
            trace_id=trace_id,
            user_id=user_id,
            request_id=request_id
        )
        
        start_time = datetime.utcnow()
        
        if cost_events:
            agent_costs = self.aggregate_costs_by_agent(cost_events)
            user_costs = self.aggregate_costs_by_user(cost_events, user_id)
        else:
            agent_costs = {}
            user_costs = {"user_id": user_id, "total_cost_usd": 0.0}
        
        latency = (datetime.utcnow() - start_time).total_seconds() * 1000
        
        self.log_cost_event(
            trace_id=trace_id,
            span_id=span.span_id,
            user_id=user_id,
            request_id=request_id,
            latency_ms=latency,
            token_usage=TokenUsage(prompt_tokens=50, completion_tokens=100, total_tokens=150),
            model_info=ModelInfo(model_name="gemini-1.5-flash", model_version="001", provider="google"),
            metadata={"analysis_type": "cost_aggregation"}
        )
        
        self.end_span(span.span_id)
        
        return {
            "trace_id": trace_id,
            "agent_costs": agent_costs,
            "user_costs": user_costs,
            "records_analyzed": len(self.cost_records)
        }
    
    def get_metrics(self) -> Dict[str, Any]:
        total_cost = sum(r.get("total_cost_usd", 0) for r in self.cost_records)
        return {
            "agent_type": self.agent_type.value,
            "total_records_analyzed": len(self.cost_records),
            "total_cost_tracked_usd": total_cost,
            "cost_events_logged": len(self.cost_events)
        }
