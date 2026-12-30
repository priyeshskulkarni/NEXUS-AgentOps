export type Role = "viewer" | "analyst" | "operator" | "admin";

export interface ProviderStatus {
  provider: string;
  status: string;
  verification_tier: string;
  default_model?: string;
  deployment?: string;
  available_models?: string[];
  note?: string;
  error?: string;
}

export interface HealthResponse {
  service: string;
  version: string;
  status: string;
  environment: string;
  database: string;
  providers: ProviderStatus[];
}

export interface AgentStepRecord {
  step_index: number;
  agent_id: string;
  agent_name: string;
  entra_agent_id: string;
  action: string;
  status: string;
  duration_ms: number;
  provider_used: string;
  model_used: string;
  fallback_triggered: boolean;
  summary: string;
  tool_calls: Array<Record<string, unknown>>;
  output: Record<string, unknown>;
  timestamp: string;
}

export interface ChartPoint {
  label: string;
  value: number;
  secondary_value?: number | null;
  anomaly: boolean;
}

export interface ChartSpec {
  chart_id: string;
  title: string;
  subtitle: string;
  chart_type: string;
  x_label: string;
  y_label: string;
  unit: string;
  points: ChartPoint[];
}

export interface SecurityAssessment {
  allowed: boolean;
  blocked_reason?: string | null;
  injection_detected: boolean;
  injection_signals: string[];
  pii_redacted: boolean;
  redacted_entities: string[];
  rbac_authorized: boolean;
  required_capabilities: string[];
  risk_tier: string;
  sanitized_prompt: string;
}

export interface ApprovalRequestRecord {
  approval_id: string;
  run_id: string;
  conversation_id: string;
  requested_by: string;
  requester_role: Role;
  agent_id: string;
  entra_agent_id: string;
  tool_name: string;
  risk_tier: string;
  reason: string;
  payload: Record<string, unknown>;
  status: "pending" | "approved" | "rejected";
  adaptive_card: Record<string, unknown>;
  decided_by?: string | null;
  decider_role?: Role | null;
  decision_note?: string | null;
  created_at: string;
  decided_at?: string | null;
}

export interface TaskRunResponse {
  run_id: string;
  conversation_id: string;
  status: string;
  prompt: string;
  sanitized_prompt: string;
  user_id: string;
  role: Role;
  provider_requested: string;
  provider_used: string;
  model_used: string;
  fallback_used: boolean;
  planned_agents: string[];
  security: SecurityAssessment;
  steps: AgentStepRecord[];
  charts: ChartSpec[];
  citations: Array<{
    doc_id: string;
    title: string;
    category: string;
    owner: string;
    excerpt: string;
  }>;
  pending_approval?: ApprovalRequestRecord | null;
  final_response: string;
  trace_id: string;
  created_at: string;
  updated_at: string;
}

export interface TraceSpanRecord {
  span_id: string;
  trace_id: string;
  parent_span_id?: string | null;
  run_id?: string | null;
  name: string;
  status: string;
  start_time: string;
  end_time: string;
  duration_ms: number;
  attributes: Record<string, unknown>;
}

export interface AuditEventRecord {
  event_id: string;
  event_type: string;
  actor_id: string;
  actor_role: string;
  run_id?: string | null;
  agent_id?: string | null;
  outcome: string;
  details: Record<string, unknown>;
  created_at: string;
}

export interface RbacRolePolicy {
  role: Role;
  description: string;
  capabilities: string[];
  can_approve_actions: boolean;
  max_risk_tier: string;
}

export interface AgentBlueprint {
  agent_id: string;
  display_name: string;
  entra_agent_id: string;
  blueprint_id: string;
  human_sponsor: string;
  department: string;
  lifecycle_state: string;
  risk_tier: string;
  allowed_roles: Role[];
  allowed_mcp_tools: string[];
  conditional_access_policy: string;
  requires_hitl_for_writes: boolean;
  protocols: string[];
  description: string;
}

export interface Agent365Inventory {
  control_plane: string;
  tenant_id: string;
  environment: string;
  telemetry: {
    standard: string;
    otlp_export_active: boolean;
    local_span_capture_active: boolean;
  };
  governance_pillars: Record<string, string>;
  agents: AgentBlueprint[];
}

export interface EvalCaseResult {
  case_id: string;
  category: string;
  description: string;
  passed: boolean;
  actual_status: string;
  planned_agents: string[];
  provider_used: string;
  model_used: string;
  latency_ms: number;
  failures: string[];
}

export interface EvalReport {
  suite: string;
  executed_at: string;
  provider_requested: string;
  summary: {
    total_cases: number;
    passed: number;
    failed: number;
    pass_rate_pct: number;
    avg_latency_ms: number;
  };
  results: EvalCaseResult[];
}
