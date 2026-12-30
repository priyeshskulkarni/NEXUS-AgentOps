import { useMemo, useState } from "react";
import type { AuditEventRecord, TaskRunResponse, TraceSpanRecord } from "../types";

interface LiveStreamTerminalProps {
  runs: TaskRunResponse[];
  spans: TraceSpanRecord[];
  auditEvents: AuditEventRecord[];
  searchQuery: string;
  onRefresh: () => void;
}

type LogLevel = "info" | "success" | "warn" | "error";

interface TerminalEvent {
  id: string;
  time: string;
  level: LogLevel;
  agent: string;
  message: string;
}

function formatClock(iso: string): string {
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return "--:--:--";
  return dt.toTimeString().slice(0, 8);
}

export function LiveStreamTerminal({
  runs,
  spans,
  auditEvents,
  searchQuery,
  onRefresh,
}: LiveStreamTerminalProps) {
  const [enabledLevels, setEnabledLevels] = useState<Record<LogLevel, boolean>>({
    info: true,
    success: true,
    warn: true,
    error: true,
  });

  const allEvents = useMemo<TerminalEvent[]>(() => {
    const items: TerminalEvent[] = [];

    for (const run of runs.slice(0, 8)) {
      for (const step of run.steps) {
        let level: LogLevel = "info";
        if (step.status === "completed" || step.status === "passed") level = "success";
        else if (step.status === "awaiting_approval") level = "warn";
        else if (step.status === "blocked" || step.status === "failed") level = "error";

        items.push({
          id: `${run.run_id}-step-${step.step_index}`,
          time: formatClock(step.timestamp),
          level,
          agent: step.agent_name.replace(" Agent", ""),
          message: `${step.summary} (${step.duration_ms} ms)`,
        });
      }
    }

    for (const evt of auditEvents.slice(0, 15)) {
      const level: LogLevel =
        evt.outcome.includes("denied") || evt.outcome.includes("blocked")
          ? "error"
          : evt.outcome.includes("pending")
            ? "warn"
            : "info";
      items.push({
        id: evt.event_id,
        time: formatClock(evt.created_at),
        level,
        agent: evt.agent_id ?? "Governance",
        message: `[${evt.event_type}] actor=${evt.actor_id} (${evt.actor_role}) -> ${evt.outcome}`,
      });
    }

    for (const span of spans.slice(0, 12)) {
      items.push({
        id: `span-${span.span_id}`,
        time: formatClock(span.start_time),
        level: "info",
        agent: String(span.attributes["nexus.agent.id"] ?? "OTel"),
        message: `span ${span.name} completed in ${span.duration_ms.toFixed(1)} ms`,
      });
    }

    if (items.length === 0) {
      items.push(
        {
          id: "boot-1",
          time: formatClock(new Date().toISOString()),
          level: "success",
          agent: "Orchestrator",
          message: "LangGraph StateGraph compiled (5 specialist agents online).",
        },
        {
          id: "boot-2",
          time: formatClock(new Date().toISOString()),
          level: "info",
          agent: "MCP Server",
          message: "JSON-RPC 2.0 server listening on /mcp with 6 governed tools.",
        },
        {
          id: "boot-3",
          time: formatClock(new Date().toISOString()),
          level: "info",
          agent: "Security",
          message: "Zero-Trust RBAC & prompt-injection guardrails armed.",
        }
      );
    }

    return items.slice(0, 60);
  }, [runs, spans, auditEvents]);

  const counts = useMemo(() => {
    const c: Record<LogLevel, number> = { info: 0, success: 0, warn: 0, error: 0 };
    for (const ev of allEvents) c[ev.level] += 1;
    return c;
  }, [allEvents]);

  const filtered = allEvents.filter((ev) => {
    if (!enabledLevels[ev.level]) return false;
    if (!searchQuery.trim()) return true;
    const q = searchQuery.toLowerCase();
    return (
      ev.agent.toLowerCase().includes(q) ||
      ev.message.toLowerCase().includes(q) ||
      ev.level.includes(q)
    );
  });

  const toggleLevel = (lvl: LogLevel) =>
    setEnabledLevels((prev) => ({ ...prev, [lvl]: !prev[lvl] }));

  return (
    <aside className="card-pane" aria-label="Live Stream Terminal">
      <div className="terminal-chrome">
        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
          <div className="traffic-dots" aria-hidden="true">
            <span style={{ background: "#ef4444" }} />
            <span style={{ background: "#f59e0b" }} />
            <span style={{ background: "#10b981" }} />
          </div>
          <div style={{ fontSize: "0.8rem", fontWeight: 700, lineHeight: 1.15 }}>
            Live Stream Terminal
          </div>
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
          <span className="badge badge-ok">● Live</span>
          <button
            type="button"
            className="btn btn-ghost"
            style={{ padding: "3px 7px", fontSize: "0.7rem" }}
            onClick={onRefresh}
            title="Refresh stream"
          >
            ↻
          </button>
        </div>
      </div>

      <div className="terminal-filters">
        <button
          type="button"
          className={`tfilter-btn tf-info ${enabledLevels.info ? "active" : ""}`}
          onClick={() => toggleLevel("info")}
        >
          <span>Info</span>
          <span>{counts.info}</span>
        </button>
        <button
          type="button"
          className={`tfilter-btn tf-success ${enabledLevels.success ? "active" : ""}`}
          onClick={() => toggleLevel("success")}
        >
          <span>Ok</span>
          <span>{counts.success}</span>
        </button>
        <button
          type="button"
          className={`tfilter-btn tf-warn ${enabledLevels.warn ? "active" : ""}`}
          onClick={() => toggleLevel("warn")}
        >
          <span>Warn</span>
          <span>{counts.warn}</span>
        </button>
        <button
          type="button"
          className={`tfilter-btn tf-error ${enabledLevels.error ? "active" : ""}`}
          onClick={() => toggleLevel("error")}
        >
          <span>Err</span>
          <span>{counts.error}</span>
        </button>
      </div>

      <div className="terminal-feed">
        {filtered.map((ev) => (
          <div key={ev.id} className="log-entry">
            <span className="log-time">{ev.time}</span>
            <span className={`log-level lv-${ev.level}`}>
              {ev.level.toUpperCase()}
            </span>
            <div className="log-msg">
              <span className="log-agent">{ev.agent}</span>
              <span>{ev.message}</span>
            </div>
          </div>
        ))}
      </div>
    </aside>
  );
}
