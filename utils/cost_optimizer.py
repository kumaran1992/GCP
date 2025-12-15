from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from models.schemas import (
    CostEvent,
    AgentType,
    CostOptimizationRecommendation
)


class CostOptimizer:
    
    MODEL_CAPABILITIES = {
        "gemini-1.5-pro": {"complexity": "high", "cost_tier": 3, "quality": 0.95},
        "gemini-1.5-flash": {"complexity": "medium", "cost_tier": 1, "quality": 0.85},
        "gemini-1.0-pro": {"complexity": "medium", "cost_tier": 2, "quality": 0.80},
        "text-bison": {"complexity": "low", "cost_tier": 1, "quality": 0.70},
    }
    
    MODEL_PRICING = {
        "gemini-1.5-pro": 0.00125,
        "gemini-1.5-flash": 0.000075,
        "gemini-1.0-pro": 0.0005,
        "text-bison": 0.0005,
    }
    
    def __init__(self):
        self.recommendations: List[CostOptimizationRecommendation] = []
        self.cache_hit_predictions: Dict[str, float] = {}
    
    def analyze_model_selection(
        self,
        events: List[CostEvent]
    ) -> List[CostOptimizationRecommendation]:
        recommendations = []
        
        model_usage: Dict[str, Dict[str, Any]] = {}
        for event in events:
            if not event.model_info:
                continue
            
            model = event.model_info.model_name
            if model not in model_usage:
                model_usage[model] = {
                    "count": 0,
                    "total_tokens": 0,
                    "total_cost": 0.0,
                    "avg_latency": 0.0,
                    "latencies": []
                }
            
            model_usage[model]["count"] += 1
            if event.token_usage:
                model_usage[model]["total_tokens"] += event.token_usage.total_tokens
                rate = self.MODEL_PRICING.get(model, 0.001)
                model_usage[model]["total_cost"] += (event.token_usage.total_tokens / 1000) * rate
            model_usage[model]["latencies"].append(event.latency_ms)
        
        for model, data in model_usage.items():
            if data["latencies"]:
                data["avg_latency"] = sum(data["latencies"]) / len(data["latencies"])
            del data["latencies"]
        
        pro_usage = model_usage.get("gemini-1.5-pro", {})
        flash_usage = model_usage.get("gemini-1.5-flash", {})
        
        if pro_usage.get("count", 0) > flash_usage.get("count", 0) * 0.5:
            potential_savings = pro_usage.get("total_cost", 0) * 0.7
            recommendations.append(CostOptimizationRecommendation(
                category="model_routing",
                title="Implement intelligent model routing",
                description="Route simple queries to Gemini 1.5 Flash instead of Pro. Analysis shows significant Pro usage that could be handled by Flash.",
                estimated_savings_usd=potential_savings,
                estimated_savings_percent=40.0,
                implementation_effort="medium",
                priority=1,
                affected_models=["gemini-1.5-pro", "gemini-1.5-flash"],
                action_items=[
                    "Build query complexity classifier using embedding similarity",
                    "Set up A/B testing framework for quality monitoring",
                    "Implement fallback to Pro when Flash quality drops",
                    "Monitor user satisfaction metrics"
                ]
            ))
        
        return recommendations
    
    def analyze_caching_opportunities(
        self,
        events: List[CostEvent]
    ) -> List[CostOptimizationRecommendation]:
        recommendations = []
        
        user_patterns: Dict[str, int] = {}
        agent_patterns: Dict[str, int] = {}
        
        for event in events:
            user_patterns[event.user_id] = user_patterns.get(event.user_id, 0) + 1
            agent_patterns[event.agent_type.value] = agent_patterns.get(event.agent_type.value, 0) + 1
        
        total_requests = len(events)
        estimated_cache_rate = 0.25
        
        if total_requests > 100:
            total_cost = sum(
                (e.token_usage.total_tokens / 1000) * self.MODEL_PRICING.get(
                    e.model_info.model_name if e.model_info else "gemini-1.5-flash", 0.001
                )
                for e in events if e.token_usage
            )
            
            potential_savings = total_cost * estimated_cache_rate
            
            recommendations.append(CostOptimizationRecommendation(
                category="caching",
                title="Implement semantic response caching",
                description="Cache responses for semantically similar queries. Based on request patterns, approximately 25% of requests could be served from cache.",
                estimated_savings_usd=potential_savings,
                estimated_savings_percent=25.0,
                implementation_effort="high",
                priority=2,
                action_items=[
                    "Implement embedding-based cache key generation",
                    "Set up Redis or Memcached for response storage",
                    "Define cache invalidation policies",
                    "Monitor cache hit rates and quality metrics",
                    "Implement cache warming for common queries"
                ]
            ))
        
        return recommendations
    
    def analyze_token_optimization(
        self,
        events: List[CostEvent]
    ) -> List[CostOptimizationRecommendation]:
        recommendations = []
        
        if not events:
            return recommendations
        
        avg_prompt_tokens = sum(
            e.token_usage.prompt_tokens for e in events if e.token_usage
        ) / len(events)
        
        avg_completion_tokens = sum(
            e.token_usage.completion_tokens for e in events if e.token_usage
        ) / len(events)
        
        if avg_prompt_tokens > 1000:
            recommendations.append(CostOptimizationRecommendation(
                category="prompt_optimization",
                title="Optimize system prompts to reduce input tokens",
                description=f"Average prompt size is {avg_prompt_tokens:.0f} tokens. Condensing prompts can reduce costs by 15-20%.",
                estimated_savings_percent=15.0,
                implementation_effort="low",
                priority=3,
                action_items=[
                    "Audit and streamline system prompts",
                    "Use shorter, more direct instructions",
                    "Implement dynamic prompt selection based on task",
                    "Remove redundant context from prompts"
                ]
            ))
        
        if avg_completion_tokens > 500:
            recommendations.append(CostOptimizationRecommendation(
                category="output_optimization",
                title="Implement response length controls",
                description=f"Average response size is {avg_completion_tokens:.0f} tokens. Setting appropriate max_tokens can reduce costs.",
                estimated_savings_percent=10.0,
                implementation_effort="low",
                priority=4,
                action_items=[
                    "Set max_tokens based on task requirements",
                    "Implement summarization for long responses",
                    "Use structured output formats (JSON) for conciseness",
                    "Early-stop generation when answer is complete"
                ]
            ))
        
        return recommendations
    
    def analyze_batching_opportunities(
        self,
        events: List[CostEvent]
    ) -> List[CostOptimizationRecommendation]:
        recommendations = []
        
        hourly_distribution: Dict[int, int] = {}
        for event in events:
            hour = event.timestamp.hour
            hourly_distribution[hour] = hourly_distribution.get(hour, 0) + 1
        
        if hourly_distribution:
            max_hour = max(hourly_distribution.values())
            min_hour = min(hourly_distribution.values()) if min(hourly_distribution.values()) > 0 else 1
            
            if max_hour / min_hour > 5:
                recommendations.append(CostOptimizationRecommendation(
                    category="batching",
                    title="Implement request batching during peak hours",
                    description="Traffic analysis shows significant peaks. Batching requests during high-traffic periods can improve throughput and reduce per-request overhead.",
                    estimated_savings_percent=8.0,
                    implementation_effort="medium",
                    priority=5,
                    action_items=[
                        "Implement request queue for non-urgent tasks",
                        "Set up batch processing windows",
                        "Configure adaptive batch sizes based on load",
                        "Monitor latency impact on batched requests"
                    ]
                ))
        
        return recommendations
    
    def analyze_concurrency_limits(
        self,
        events: List[CostEvent]
    ) -> List[CostOptimizationRecommendation]:
        recommendations = []
        
        error_events = [e for e in events if e.error_type == "rate_limit"]
        
        if len(error_events) > len(events) * 0.02:
            recommendations.append(CostOptimizationRecommendation(
                category="concurrency",
                title="Optimize concurrency limits to reduce rate limit errors",
                description=f"{len(error_events)} rate limit errors detected. Implementing adaptive concurrency can reduce failed requests and retry costs.",
                estimated_savings_percent=5.0,
                implementation_effort="medium",
                priority=6,
                action_items=[
                    "Implement adaptive rate limiting based on API responses",
                    "Set up request queuing with backpressure",
                    "Configure per-model concurrency limits",
                    "Implement exponential backoff for retries"
                ]
            ))
        
        return recommendations
    
    def generate_all_recommendations(
        self,
        events: List[CostEvent]
    ) -> List[CostOptimizationRecommendation]:
        all_recommendations = []
        
        all_recommendations.extend(self.analyze_model_selection(events))
        all_recommendations.extend(self.analyze_caching_opportunities(events))
        all_recommendations.extend(self.analyze_token_optimization(events))
        all_recommendations.extend(self.analyze_batching_opportunities(events))
        all_recommendations.extend(self.analyze_concurrency_limits(events))
        
        all_recommendations.sort(key=lambda r: r.priority)
        
        self.recommendations = all_recommendations
        return all_recommendations
    
    def get_optimization_summary(
        self,
        events: List[CostEvent]
    ) -> Dict[str, Any]:
        recommendations = self.generate_all_recommendations(events)
        
        total_potential_savings = sum(r.estimated_savings_usd for r in recommendations)
        avg_savings_percent = sum(r.estimated_savings_percent for r in recommendations) / len(recommendations) if recommendations else 0
        
        return {
            "total_recommendations": len(recommendations),
            "total_potential_savings_usd": round(total_potential_savings, 2),
            "avg_savings_percent": round(avg_savings_percent, 1),
            "recommendations_by_category": {
                cat: len([r for r in recommendations if r.category == cat])
                for cat in set(r.category for r in recommendations)
            },
            "high_priority_count": len([r for r in recommendations if r.priority <= 2]),
            "low_effort_count": len([r for r in recommendations if r.implementation_effort == "low"])
        }
