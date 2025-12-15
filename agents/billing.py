from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
import uuid

from agents.base import BaseAgent
from models.schemas import (
    AgentType,
    CostEvent,
    BillingRecord,
    UserBillingSummary,
    GCPService
)


class BillingAgent(BaseAgent):
    
    def __init__(self):
        super().__init__(AgentType.BILLING)
        self.billing_records: Dict[str, BillingRecord] = {}
        self.user_summaries: Dict[str, UserBillingSummary] = {}
        self.invoice_queue: List[str] = []
    
    def create_billing_record(
        self,
        trace_id: str,
        user_id: str,
        request_id: str,
        cost_events: List[CostEvent],
        period_start: Optional[datetime] = None,
        period_end: Optional[datetime] = None
    ) -> BillingRecord:
        now = datetime.utcnow()
        
        record = BillingRecord(
            trace_id=trace_id,
            user_id=user_id,
            request_id=request_id,
            period_start=period_start or (now - timedelta(hours=1)),
            period_end=period_end or now
        )
        
        agent_costs: Dict[str, float] = {}
        gcp_costs: Dict[str, float] = {}
        total_tokens = 0
        model_cost = 0.0
        infra_cost = 0.0
        
        for event in cost_events:
            if event.trace_id != trace_id:
                continue
            
            agent_key = event.agent_type.value
            agent_costs[agent_key] = agent_costs.get(agent_key, 0.0) + event.gcp_cost_usd
            
            if event.gcp_service:
                service_key = event.gcp_service.value
                gcp_costs[service_key] = gcp_costs.get(service_key, 0.0) + event.gcp_cost_usd
                infra_cost += event.gcp_cost_usd
            
            if event.token_usage:
                total_tokens += event.token_usage.total_tokens
                model_cost += self._estimate_model_cost(event)
        
        record.agent_costs = agent_costs
        record.gcp_service_costs = gcp_costs
        record.total_tokens = total_tokens
        record.total_model_cost_usd = model_cost
        record.total_infrastructure_cost_usd = infra_cost
        record.total_cost_usd = model_cost + infra_cost
        record.cost_events_count = len([e for e in cost_events if e.trace_id == trace_id])
        record.validation_status = "validated"
        
        self.billing_records[record.record_id] = record
        return record
    
    def _estimate_model_cost(self, event: CostEvent) -> float:
        if not event.model_info or not event.token_usage:
            return 0.0
        
        pricing = {
            "gemini-1.5-pro": 0.00125,
            "gemini-1.5-flash": 0.000075,
            "gemini-1.0-pro": 0.0005,
        }
        
        rate = pricing.get(event.model_info.model_name, 0.001)
        return (event.token_usage.total_tokens / 1000) * rate
    
    def generate_user_summary(
        self,
        user_id: str,
        period_start: datetime,
        period_end: datetime
    ) -> UserBillingSummary:
        user_records = [
            r for r in self.billing_records.values()
            if r.user_id == user_id
            and r.period_start >= period_start
            and r.period_end <= period_end
        ]
        
        summary = UserBillingSummary(
            user_id=user_id,
            period_start=period_start,
            period_end=period_end
        )
        
        cost_by_agent: Dict[str, float] = {}
        cost_by_service: Dict[str, float] = {}
        
        for record in user_records:
            summary.total_requests += 1
            summary.total_tokens += record.total_tokens
            summary.total_cost_usd += record.total_cost_usd
            summary.billing_records.append(record.record_id)
            
            for agent, cost in record.agent_costs.items():
                cost_by_agent[agent] = cost_by_agent.get(agent, 0.0) + cost
            
            for service, cost in record.gcp_service_costs.items():
                cost_by_service[service] = cost_by_service.get(service, 0.0) + cost
        
        summary.cost_by_agent = cost_by_agent
        summary.cost_by_gcp_service = cost_by_service
        
        self.user_summaries[f"{user_id}_{period_start.isoformat()}"] = summary
        return summary
    
    def aggregate_billing_by_period(
        self,
        period_start: datetime,
        period_end: datetime
    ) -> Dict[str, Any]:
        period_records = [
            r for r in self.billing_records.values()
            if r.period_start >= period_start and r.period_end <= period_end
        ]
        
        total_cost = sum(r.total_cost_usd for r in period_records)
        total_tokens = sum(r.total_tokens for r in period_records)
        
        by_user: Dict[str, float] = {}
        by_agent: Dict[str, float] = {}
        by_service: Dict[str, float] = {}
        
        for record in period_records:
            by_user[record.user_id] = by_user.get(record.user_id, 0.0) + record.total_cost_usd
            
            for agent, cost in record.agent_costs.items():
                by_agent[agent] = by_agent.get(agent, 0.0) + cost
            
            for service, cost in record.gcp_service_costs.items():
                by_service[service] = by_service.get(service, 0.0) + cost
        
        return {
            "period_start": period_start.isoformat(),
            "period_end": period_end.isoformat(),
            "total_records": len(period_records),
            "total_cost_usd": total_cost,
            "total_tokens": total_tokens,
            "cost_by_user": by_user,
            "cost_by_agent": by_agent,
            "cost_by_service": by_service
        }
    
    def queue_invoice(self, user_id: str) -> str:
        invoice_id = f"INV-{user_id}-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}"
        self.invoice_queue.append(invoice_id)
        return invoice_id
    
    def process(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        trace_id = input_data.get("trace_id", str(uuid.uuid4()))
        user_id = input_data.get("user_id", "unknown")
        request_id = input_data.get("request_id", str(uuid.uuid4()))
        cost_events = input_data.get("cost_events", [])
        
        span = self.start_span(
            operation_name="generate_billing",
            trace_id=trace_id,
            user_id=user_id,
            request_id=request_id
        )
        
        start_time = datetime.utcnow()
        
        billing_record = self.create_billing_record(
            trace_id=trace_id,
            user_id=user_id,
            request_id=request_id,
            cost_events=cost_events
        )
        
        now = datetime.utcnow()
        user_summary = self.generate_user_summary(
            user_id=user_id,
            period_start=now - timedelta(days=30),
            period_end=now
        )
        
        latency = (datetime.utcnow() - start_time).total_seconds() * 1000
        
        self.log_cost_event(
            trace_id=trace_id,
            span_id=span.span_id,
            user_id=user_id,
            request_id=request_id,
            latency_ms=latency,
            metadata={"billing_record_id": billing_record.record_id}
        )
        
        self.end_span(span.span_id)
        
        return {
            "trace_id": trace_id,
            "billing_record": billing_record.model_dump(),
            "user_summary": {
                "user_id": user_summary.user_id,
                "total_cost_usd": user_summary.total_cost_usd,
                "total_requests": user_summary.total_requests,
                "total_tokens": user_summary.total_tokens
            }
        }
    
    def get_metrics(self) -> Dict[str, Any]:
        total_billed = sum(r.total_cost_usd for r in self.billing_records.values())
        return {
            "agent_type": self.agent_type.value,
            "total_billing_records": len(self.billing_records),
            "total_user_summaries": len(self.user_summaries),
            "total_billed_usd": total_billed,
            "pending_invoices": len(self.invoice_queue),
            "cost_events_logged": len(self.cost_events)
        }
