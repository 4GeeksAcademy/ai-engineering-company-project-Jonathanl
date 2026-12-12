import { getTelemetryUserId } from "./telemetryContext";

const SCHEMA_VERSION = "1.0.0";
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

  registerLifecycleHandlers();
  queue.push({
    event_id: crypto.randomUUID(),
    timestamp: new Date().toISOString(),
    session_id: getSessionId(),
    user_id: getTelemetryUserId(),
    event_type: eventType,
    schemaVersion: SCHEMA_VERSION,
    requestId: crypto.randomUUID(),
    properties,
  });

  if (queue.length >= MAX_BATCH_SIZE) {
    void flushQueue();
  } else {
    scheduleFlush();
  }
}