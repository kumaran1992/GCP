from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional, List, Dict, Any
from enum import Enum
import uuid


class AgentType(str, Enum):
    COORDINATOR = "coordinator"
    COST_ANALYSIS = "cost_analysis"
    RESOURCE_MONITORING = "resource_monitoring"
    BILLING = "billing"


class GCPService(str, Enum):
    VERTEX_AI = "vertex_ai"
    CLOUD_RUN = "cloud_run"
    ARTIFACT_REGISTRY = "artifact_registry"
    AGENT_ENGINE = "agent_engine"
    CLOUD_STORAGE = "cloud_storage"
    BIGQUERY = "bigquery"


class AlertSeverity(str, Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


class TokenUsage(BaseModel):
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    
    @property
    def computed_total(self) -> int:
        return self.prompt_tokens + self.completion_tokens


class ModelInfo(BaseModel):
    model_name: str
    model_version: str
    provider: str = "google"


class CostEvent(BaseModel):
    event_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    trace_id: str
    span_id: str
    parent_span_id: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    agent_type: AgentType
    user_id: str
    request_id: str
    
    model_info: Optional[ModelInfo] = None
    token_usage: Optional[TokenUsage] = None
    
    gcp_service: Optional[GCPService] = None
    gcp_cost_usd: float = 0.0
    
    tool_calls: List[Dict[str, Any]] = Field(default_factory=list)
    external_api_calls: List[Dict[str, Any]] = Field(default_factory=list)
    
    latency_ms: float = 0.0
    execution_time_ms: float = 0.0
    
    error_type: Optional[str] = None
    retry_count: int = 0
    fallback_used: bool = False
    
    metadata: Dict[str, Any] = Field(default_factory=dict)


class TraceSpan(BaseModel):
    trace_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    span_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    parent_span_id: Optional[str] = None
    operation_name: str
    agent_type: AgentType
    user_id: str
    request_id: str
    
    start_time: datetime = Field(default_factory=datetime.utcnow)
    end_time: Optional[datetime] = None
    duration_ms: Optional[float] = None
    
    status: str = "in_progress"
    cost_events: List[CostEvent] = Field(default_factory=list)
    child_spans: List[str] = Field(default_factory=list)
    
    tags: Dict[str, str] = Field(default_factory=dict)
    logs: List[Dict[str, Any]] = Field(default_factory=list)


class AgentMetrics(BaseModel):
    agent_type: AgentType
    period_start: datetime
    period_end: datetime
    
    total_requests: int = 0
    successful_requests: int = 0
    failed_requests: int = 0
    error_rate: float = 0.0
    
    total_tokens: int = 0
    avg_tokens_per_request: float = 0.0
    
    total_cost_usd: float = 0.0
    avg_cost_per_request: float = 0.0
    
    avg_latency_ms: float = 0.0
    p50_latency_ms: float = 0.0
    p95_latency_ms: float = 0.0
    p99_latency_ms: float = 0.0
    
    concurrency_peak: int = 0
    throughput_per_minute: float = 0.0


class GCPServiceCost(BaseModel):
    service: GCPService
    period_start: datetime
    period_end: datetime
    
    total_cost_usd: float = 0.0
    usage_quantity: float = 0.0
    usage_unit: str = ""
    
    cost_breakdown: Dict[str, float] = Field(default_factory=dict)


class BillingRecord(BaseModel):
    record_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    trace_id: str
    user_id: str
    request_id: str
    
    period_start: datetime
    period_end: datetime
    
    agent_costs: Dict[str, float] = Field(default_factory=dict)
    gcp_service_costs: Dict[str, float] = Field(default_factory=dict)
    
    total_tokens: int = 0
    total_model_cost_usd: float = 0.0
    total_infrastructure_cost_usd: float = 0.0
    total_cost_usd: float = 0.0
    
    cost_events_count: int = 0
    validation_status: str = "pending"
    validation_errors: List[str] = Field(default_factory=list)


class UserBillingSummary(BaseModel):
    user_id: str
    period_start: datetime
    period_end: datetime
    
    total_requests: int = 0
    total_tokens: int = 0
    
    cost_by_agent: Dict[str, float] = Field(default_factory=dict)
    cost_by_gcp_service: Dict[str, float] = Field(default_factory=dict)
    cost_by_model: Dict[str, float] = Field(default_factory=dict)
    
    total_cost_usd: float = 0.0
    billing_records: List[str] = Field(default_factory=list)


class ValidationAlert(BaseModel):
    alert_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    severity: AlertSeverity
    alert_type: str
    
    message: str
    details: Dict[str, Any] = Field(default_factory=dict)
    
    trace_id: Optional[str] = None
    user_id: Optional[str] = None
    agent_type: Optional[AgentType] = None
    
    resolved: bool = False
    resolution_notes: Optional[str] = None


class CostOptimizationRecommendation(BaseModel):
    recommendation_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    
    category: str
    title: str
    description: str
    
    estimated_savings_usd: float = 0.0
    estimated_savings_percent: float = 0.0
    
    implementation_effort: str = "medium"
    priority: int = 1
    
    affected_agents: List[AgentType] = Field(default_factory=list)
    affected_models: List[str] = Field(default_factory=list)
    
    action_items: List[str] = Field(default_factory=list)
