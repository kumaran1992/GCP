from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Dict, List, Optional
import uuid

from models.schemas import (
    AgentType,
    CostEvent,
    TraceSpan,
    TokenUsage,
    ModelInfo
)


class BaseAgent(ABC):
    
    def __init__(self, agent_type: AgentType):
        self.agent_type = agent_type
        self.cost_events: List[CostEvent] = []
        self.active_spans: Dict[str, TraceSpan] = {}
    
    def start_span(
        self,
        operation_name: str,
        trace_id: str,
        user_id: str,
        request_id: str,
        parent_span_id: Optional[str] = None
    ) -> TraceSpan:
        span = TraceSpan(
            trace_id=trace_id,
            span_id=str(uuid.uuid4()),
            parent_span_id=parent_span_id,
            operation_name=operation_name,
            agent_type=self.agent_type,
            user_id=user_id,
            request_id=request_id,
            start_time=datetime.utcnow()
        )
        self.active_spans[span.span_id] = span
        return span
    
    def end_span(self, span_id: str, status: str = "completed") -> Optional[TraceSpan]:
        if span_id not in self.active_spans:
            return None
        
        span = self.active_spans.pop(span_id)
        span.end_time = datetime.utcnow()
        span.duration_ms = (span.end_time - span.start_time).total_seconds() * 1000
        span.status = status
        return span
    
    def log_cost_event(
        self,
        trace_id: str,
        span_id: str,
        user_id: str,
        request_id: str,
        token_usage: Optional[TokenUsage] = None,
        model_info: Optional[ModelInfo] = None,
        latency_ms: float = 0.0,
        gcp_cost_usd: float = 0.0,
        error_type: Optional[str] = None,
        retry_count: int = 0,
        metadata: Optional[Dict[str, Any]] = None
    ) -> CostEvent:
        event = CostEvent(
            trace_id=trace_id,
            span_id=span_id,
            agent_type=self.agent_type,
            user_id=user_id,
            request_id=request_id,
            token_usage=token_usage,
            model_info=model_info,
            latency_ms=latency_ms,
            gcp_cost_usd=gcp_cost_usd,
            error_type=error_type,
            retry_count=retry_count,
            metadata=metadata or {}
        )
        self.cost_events.append(event)
        return event
    
    def get_cost_events(self) -> List[CostEvent]:
        return self.cost_events.copy()
    
    def clear_cost_events(self) -> None:
        self.cost_events.clear()
    
    @abstractmethod
    def process(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        pass
    
    @abstractmethod
    def get_metrics(self) -> Dict[str, Any]:
        pass
