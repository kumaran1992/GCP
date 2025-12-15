from datetime import datetime
from typing import Any, Dict, List, Optional
import uuid

from agents.base import BaseAgent
from models.schemas import (
    AgentType,
    CostEvent,
    TraceSpan,
    TokenUsage,
    ModelInfo
)


class CoordinatorAgent(BaseAgent):
    
    def __init__(self):
        super().__init__(AgentType.COORDINATOR)
        self.routing_decisions: List[Dict[str, Any]] = []
        self.aggregated_results: Dict[str, Any] = {}
    
    def route_request(
        self,
        request_type: str,
        complexity: str = "medium"
    ) -> List[AgentType]:
        routing_map = {
            "cost_query": [AgentType.COST_ANALYSIS],
            "resource_query": [AgentType.RESOURCE_MONITORING],
            "billing_query": [AgentType.BILLING],
            "full_analysis": [
                AgentType.COST_ANALYSIS,
                AgentType.RESOURCE_MONITORING,
                AgentType.BILLING
            ],
            "dashboard_refresh": [
                AgentType.COST_ANALYSIS,
                AgentType.RESOURCE_MONITORING
            ]
        }
        
        agents = routing_map.get(request_type, [AgentType.COST_ANALYSIS])
        
        self.routing_decisions.append({
            "timestamp": datetime.utcnow().isoformat(),
            "request_type": request_type,
            "complexity": complexity,
            "routed_to": [a.value for a in agents]
        })
        
        return agents
    
    def aggregate_results(
        self,
        trace_id: str,
        results: Dict[AgentType, Dict[str, Any]]
    ) -> Dict[str, Any]:
        aggregated = {
            "trace_id": trace_id,
            "timestamp": datetime.utcnow().isoformat(),
            "agent_results": {},
            "summary": {}
        }
        
        total_cost = 0.0
        total_tokens = 0
        
        for agent_type, result in results.items():
            aggregated["agent_results"][agent_type.value] = result
            total_cost += result.get("cost_usd", 0.0)
            total_tokens += result.get("tokens", 0)
        
        aggregated["summary"] = {
            "total_cost_usd": total_cost,
            "total_tokens": total_tokens,
            "agents_involved": len(results),
            "status": "completed"
        }
        
        self.aggregated_results[trace_id] = aggregated
        return aggregated
    
    def process(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        trace_id = input_data.get("trace_id", str(uuid.uuid4()))
        user_id = input_data.get("user_id", "unknown")
        request_id = input_data.get("request_id", str(uuid.uuid4()))
        request_type = input_data.get("request_type", "cost_query")
        
        span = self.start_span(
            operation_name=f"coordinate_{request_type}",
            trace_id=trace_id,
            user_id=user_id,
            request_id=request_id
        )
        
        target_agents = self.route_request(request_type)
        
        self.log_cost_event(
            trace_id=trace_id,
            span_id=span.span_id,
            user_id=user_id,
            request_id=request_id,
            latency_ms=5.0,
            metadata={"routed_agents": [a.value for a in target_agents]}
        )
        
        self.end_span(span.span_id)
        
        return {
            "trace_id": trace_id,
            "target_agents": [a.value for a in target_agents],
            "routing_decision": self.routing_decisions[-1] if self.routing_decisions else None
        }
    
    def get_metrics(self) -> Dict[str, Any]:
        return {
            "agent_type": self.agent_type.value,
            "total_routing_decisions": len(self.routing_decisions),
            "total_aggregations": len(self.aggregated_results),
            "cost_events_logged": len(self.cost_events)
        }
