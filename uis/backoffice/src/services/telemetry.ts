import { getTelemetryUserId } from "./telemetryContext";
import { TELEMETRY_SCHEMA_VERSION } from "./telemetrySchema";

const BATCH_INTERVAL_MS = 10_000;
const MAX_BATCH_SIZE = 20;
const MAX_RETRIES = 3;
const INITIAL_RETRY_DELAY_MS = 500;

interface TelemetryEvent {
  event_id: string;
  timestamp: string;
  session_id: string;
  user_id: string | null;
  event_type: string;
  schemaVersion: string;
  requestId: string;
  properties: Record<string, unknown>;
}

let queue: TelemetryEvent[] = [];
let sessionId: string | null = null;
let flushTimer: ReturnType<typeof setTimeout> | null = null;
let activeFlush: Promise<void> | null = null;
let lifecycleRegistered = false;

const telemetryProperties: Record<string, Record<string, readonly string[]>> = {
  backoffice_section_viewed: {
    section: ["inventory", "incidents", "suppliers", "profiles", "users", "reports", "other"],
  },
  frontend_error_reported: {
    error_class: ["network", "render", "validation", "runtime", "unknown"],
    area: ["inventory", "incidents", "suppliers", "auth", "navigation", "other"],
    severity: ["warning", "error", "fatal"],
  },
  api_latency_recorded: {
    route_group: ["auth", "inventory", "incidents", "suppliers", "profiles", "users", "other"],
    method: ["GET", "POST", "PUT", "PATCH", "DELETE", "OTHER"],
    status_class: ["2xx", "3xx", "4xx", "5xx"],
    duration_ms: [],
  },
  auth_login_attempted: {
    result: ["success", "failure"],
    reason_code: ["authenticated", "authentication_failed"],
  },
};

function hasValidProperties(eventType: string, properties: Record<string, unknown>): boolean {
  const allowed = telemetryProperties[eventType];
  if (!allowed || Object.keys(properties).length !== Object.keys(allowed).length) return false;
  for (const [key, values] of Object.entries(allowed)) {
    const value = properties[key];
    if (eventType === "api_latency_recorded" && key === "duration_ms") {
      if (typeof value !== "number" || !Number.isFinite(value) || value < 0) return false;
      continue;
    }
    if (typeof value !== "string" || !values.includes(value)) return false;
  }
  if (eventType === "api_latency_recorded") {
    return true;
  }
  if (eventType === "auth_login_attempted") {
    return (properties.result === "success" && properties.reason_code === "authenticated") ||
      (properties.result === "failure" && properties.reason_code === "authentication_failed");
  }
  return true;
}

function getEndpoint(): string | null {
  const endpoint = process.env.NEXT_PUBLIC_TELEMETRY_ENDPOINT;
  return endpoint?.trim() || null;
}

function getSessionId(): string {
  if (!sessionId) sessionId = crypto.randomUUID();
  return sessionId;
}

function scheduleFlush(): void {
  if (flushTimer || queue.length === 0) return;
  flushTimer = setTimeout(() => {
    flushTimer = null;
    void flushQueue();
  }, BATCH_INTERVAL_MS);
}

function clearFlushTimer(): void {
  if (flushTimer) clearTimeout(flushTimer);
  flushTimer = null;
}

function registerLifecycleHandlers(): void {
  if (lifecycleRegistered || typeof document === "undefined") return;
  lifecycleRegistered = true;

  const flushPending = (force = false) => {
    if ((!force && document.visibilityState !== "hidden") || queue.length === 0) return;
    const endpoint = getEndpoint();
    const events = queue;
    const body = JSON.stringify({ events });

    if (endpoint && typeof navigator.sendBeacon === "function") {
      const accepted = navigator.sendBeacon(endpoint, new Blob([body], { type: "application/json" }));
      if (accepted) {
        queue = queue.slice(events.length);
        clearFlushTimer();
        return;
      }
    }

    void flushQueue(true);
  };

  document.addEventListener("visibilitychange", () => flushPending());
  window.addEventListener("pagehide", () => flushPending(true));
}

async function wait(milliseconds: number): Promise<void> {
  await new Promise<void>((resolve) => setTimeout(resolve, milliseconds));
}

async function deliver(events: TelemetryEvent[], keepalive = false): Promise<boolean> {
  const endpoint = getEndpoint();
  if (!endpoint) return false;

  for (let retry = 0; retry <= MAX_RETRIES; retry += 1) {
    try {
      const response = await fetch(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ events }),
        keepalive,
      });
      if (response.ok) return true;
    } catch {
      // Telemetry is best-effort and must never interrupt the backoffice.
    }

    if (retry < MAX_RETRIES) {
      await wait(INITIAL_RETRY_DELAY_MS * 2 ** retry);
    }
  }

  return false;
}

async function flushQueue(keepalive = false): Promise<void> {
  if (activeFlush) return activeFlush;
  if (queue.length === 0) return;

  clearFlushTimer();
  const batch = queue.splice(0, MAX_BATCH_SIZE);
  activeFlush = (async () => {
    await deliver(batch, keepalive);
    if (queue.length > 0) scheduleFlush();
  })();

  try {
    await activeFlush;
  } finally {
    activeFlush = null;
  }
}

/** Capture an allowlisted event payload; envelope fields are generated here. */
export function track(eventType: string, properties: Record<string, unknown>): void {
  if (typeof window === "undefined") return;
  if (!hasValidProperties(eventType, properties)) return;

  registerLifecycleHandlers();
  queue.push({
    event_id: crypto.randomUUID(),
    timestamp: new Date().toISOString(),
    session_id: getSessionId(),
    user_id: getTelemetryUserId(),
    event_type: eventType,
    schemaVersion: TELEMETRY_SCHEMA_VERSION,
    requestId: crypto.randomUUID(),
    properties,
  });

  if (queue.length >= MAX_BATCH_SIZE) {
    void flushQueue();
  } else {
    scheduleFlush();
  }
}