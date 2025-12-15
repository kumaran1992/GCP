import random
from datetime import datetime, timedelta
from typing import List, Dict, Any
import uuid

from models.schemas import (
    AgentType,
    GCPService,
    CostEvent,
    TokenUsage,
    ModelInfo,
    ValidationAlert,
    AlertSeverity,
    CostOptimizationRecommendation
)


class SampleDataGenerator:
    
    USERS = ["user_001", "user_002", "user_003", "user_004", "user_005",
             "user_006", "user_007", "user_008", "user_009", "user_010"]
    
    MODELS = [
        ("gemini-1.5-pro", "001"),
        ("gemini-1.5-flash", "001"),
        ("gemini-1.0-pro", "002"),
        ("text-bison", "001"),
    ]
    
    ERROR_TYPES = [
        None, None, None, None, None, None, None, None,
        "timeout", "rate_limit", "invalid_response", "quota_exceeded"
    ]
    
    def __init__(self, seed: int = 42):
        random.seed(seed)
    
    def generate_cost_events(
        self,
        num_events: int = 1000,
        days_back: int = 30
    ) -> List[CostEvent]:
        events = []
        base_time = datetime.utcnow() - timedelta(days=days_back)
        
        for i in range(num_events):
            timestamp = base_time + timedelta(
                days=random.randint(0, days_back),
                hours=random.randint(0, 23),
                minutes=random.randint(0, 59)
            )
            
            trace_id = str(uuid.uuid4())
            user_id = random.choice(self.USERS)
            agent_type = random.choice(list(AgentType))
            model_name, model_version = random.choice(self.MODELS)
            gcp_service = random.choice(list(GCPService))
            error_type = random.choice(self.ERROR_TYPES)
            
            prompt_tokens = random.randint(100, 2000)
            completion_tokens = random.randint(50, 1500)
            
            event = CostEvent(
                trace_id=trace_id,
                span_id=str(uuid.uuid4()),
                timestamp=timestamp,
                agent_type=agent_type,
                user_id=user_id,
                request_id=str(uuid.uuid4()),
                model_info=ModelInfo(
                    model_name=model_name,
                    model_version=model_version,
                    provider="google"
                ),
                token_usage=TokenUsage(
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    total_tokens=prompt_tokens + completion_tokens
                ),
                gcp_service=gcp_service,
                gcp_cost_usd=random.uniform(0.001, 0.05),
                latency_ms=random.uniform(100, 5000),
                execution_time_ms=random.uniform(150, 6000),
                error_type=error_type,
                retry_count=random.randint(0, 2) if error_type else 0,
                fallback_used=random.choice([True, False]) if error_type else False,
                tool_calls=[
                    {"name": f"tool_{j}", "latency_ms": random.uniform(10, 100)}
                    for j in range(random.randint(0, 3))
                ],
                metadata={"batch_id": i // 100}
            )
            events.append(event)
        
        return sorted(events, key=lambda e: e.timestamp)
    
    def generate_time_series_data(
        self,
        events: List[CostEvent]
    ) -> Dict[str, Any]:
        daily_costs: Dict[str, float] = {}
        hourly_costs: Dict[str, float] = {}
        
        for event in events:
            day_key = event.timestamp.strftime("%Y-%m-%d")
            hour_key = event.timestamp.strftime("%Y-%m-%d %H:00")
            
            cost = self._calculate_event_cost(event)
            
            daily_costs[day_key] = daily_costs.get(day_key, 0.0) + cost
            hourly_costs[hour_key] = hourly_costs.get(hour_key, 0.0) + cost
        
        return {
            "daily": daily_costs,
            "hourly": hourly_costs
        }
    
    def _calculate_event_cost(self, event: CostEvent) -> float:
        model_pricing = {
            "gemini-1.5-pro": 0.00125,
            "gemini-1.5-flash": 0.000075,
            "gemini-1.0-pro": 0.0005,
            "text-bison": 0.0005,
        }
        
        model_cost = 0.0
        if event.model_info and event.token_usage:
            rate = model_pricing.get(event.model_info.model_name, 0.001)
            model_cost = (event.token_usage.total_tokens / 1000) * rate
        
        return model_cost + event.gcp_cost_usd
    
    def aggregate_by_dimension(
        self,
        events: List[CostEvent],
        dimension: str
    ) -> Dict[str, float]:
        result: Dict[str, float] = {}
        
        for event in events:
            if dimension == "agent":
                key = event.agent_type.value
            elif dimension == "user":
                key = event.user_id
            elif dimension == "model":
                key = event.model_info.model_name if event.model_info else "unknown"
            elif dimension == "service":
                key = event.gcp_service.value if event.gcp_service else "unknown"
            else:
                key = "unknown"
            
            cost = self._calculate_event_cost(event)
            result[key] = result.get(key, 0.0) + cost
        
        return result
    
    def calculate_metrics(
        self,
        events: List[CostEvent]
    ) -> Dict[str, Any]:
        if not events:
            return {}
        
        total_cost = sum(self._calculate_event_cost(e) for e in events)
        total_tokens = sum(e.token_usage.total_tokens for e in events if e.token_usage)
        latencies = [e.latency_ms for e in events]
        errors = [e for e in events if e.error_type]
        
        return {
            "total_requests": len(events),
            "total_cost_usd": round(total_cost, 4),
            "total_tokens": total_tokens,
            "avg_tokens_per_request": round(total_tokens / len(events), 1) if events else 0,
            "avg_cost_per_request": round(total_cost / len(events), 6) if events else 0,
            "avg_latency_ms": round(sum(latencies) / len(latencies), 2) if latencies else 0,
            "p95_latency_ms": round(sorted(latencies)[int(len(latencies) * 0.95)], 2) if latencies else 0,
            "error_count": len(errors),
            "error_rate": round(len(errors) / len(events) * 100, 2) if events else 0,
            "unique_users": len(set(e.user_id for e in events)),
            "unique_traces": len(set(e.trace_id for e in events))
        }
    
    def generate_alerts(
        self,
        events: List[CostEvent],
        cost_threshold: float = 10.0,
        error_rate_threshold: float = 0.1
    ) -> List[ValidationAlert]:
        alerts = []
        metrics = self.calculate_metrics(events)
        
        if metrics.get("total_cost_usd", 0) > cost_threshold:
            alerts.append(ValidationAlert(
                severity=AlertSeverity.WARNING,
                alert_type="high_cost",
                message=f"Total cost ${metrics['total_cost_usd']:.2f} exceeds threshold ${cost_threshold:.2f}",
                details={"current_cost": metrics["total_cost_usd"], "threshold": cost_threshold}
            ))
        
        if metrics.get("error_rate", 0) > error_rate_threshold * 100:
            alerts.append(ValidationAlert(
                severity=AlertSeverity.CRITICAL,
                alert_type="high_error_rate",
                message=f"Error rate {metrics['error_rate']:.1f}% exceeds threshold {error_rate_threshold*100:.1f}%",
                details={"current_rate": metrics["error_rate"], "threshold": error_rate_threshold * 100}
            ))
        
        if metrics.get("p95_latency_ms", 0) > 3000:
            alerts.append(ValidationAlert(
                severity=AlertSeverity.WARNING,
                alert_type="high_latency",
                message=f"P95 latency {metrics['p95_latency_ms']:.0f}ms exceeds 3000ms threshold",
                details={"p95_latency": metrics["p95_latency_ms"]}
            ))
        
        return alerts
    
    def generate_recommendations(
        self,
        events: List[CostEvent]
    ) -> List[CostOptimizationRecommendation]:
        recommendations = []
        
        model_costs = self.aggregate_by_dimension(events, "model")
        if model_costs.get("gemini-1.5-pro", 0) > model_costs.get("gemini-1.5-flash", 0) * 2:
            recommendations.append(CostOptimizationRecommendation(
                category="model_selection",
                title="Consider using Gemini 1.5 Flash for simple queries",
                description="Analysis shows high usage of Gemini 1.5 Pro. For simpler tasks, Gemini 1.5 Flash can provide similar quality at 17x lower cost.",
                estimated_savings_usd=model_costs.get("gemini-1.5-pro", 0) * 0.3,
                estimated_savings_percent=30.0,
                implementation_effort="low",
                priority=1,
                affected_models=["gemini-1.5-pro"],
                action_items=[
                    "Implement query complexity classifier",
                    "Route simple queries to Flash model",
                    "Monitor quality metrics after switch"
                ]
            ))
        
        agent_costs = self.aggregate_by_dimension(events, "agent")
        if agent_costs:
            highest_cost_agent = max(agent_costs, key=agent_costs.get)
            recommendations.append(CostOptimizationRecommendation(
                category="caching",
                title=f"Implement response caching for {highest_cost_agent}",
                description=f"The {highest_cost_agent} agent has the highest cost. Caching frequent responses can reduce redundant model calls.",
                estimated_savings_usd=agent_costs[highest_cost_agent] * 0.2,
                estimated_savings_percent=20.0,
                implementation_effort="medium",
                priority=2,
                affected_agents=[AgentType(highest_cost_agent)],
                action_items=[
                    "Analyze request patterns for cache-able queries",
                    "Implement semantic caching layer",
                    "Set appropriate TTL based on data freshness needs"
                ]
            ))
        
        recommendations.append(CostOptimizationRecommendation(
            category="token_optimization",
            title="Optimize prompt templates to reduce token usage",
            description="Streamlining system prompts and using more concise instructions can reduce input tokens by 15-25%.",
            estimated_savings_usd=sum(self._calculate_event_cost(e) for e in events) * 0.15,
            estimated_savings_percent=15.0,
            implementation_effort="medium",
            priority=3,
            action_items=[
                "Audit current prompt templates",
                "Remove redundant instructions",
                "Use structured output formats",
                "Implement prompt compression for long contexts"
            ]
        ))
        
        return recommendations
