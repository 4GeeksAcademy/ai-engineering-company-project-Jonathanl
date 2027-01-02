import { AUTH_TOKEN_KEY } from "@/lib/auth";

export type EventType =
  | "inbound_order_created"
  | "outbound_order_created"
  | "stock_threshold_triggered"
  | "direct_stock_edit_rejected"
  | "kit_cost_variance_detected";

export type EventEnvelope = {
  event_id: string;
  timestamp: string;
  session_id: string | null;
  user_id: string | null;
  event_type: EventType;
  schemaVersion: "1.0.0";
  requestId: string | null;
  properties: Record<string, string | number>;
};

const MAX_BATCH_SIZE = 2;
const MAX_QUEUE_SIZE = 1_000;
const FLUSH_INTERVAL_MS = 10_000;
let queue: EventEnvelope[] = [];
let sessionId: string | null = null;
let timer: ReturnType<typeof setTimeout> | null = null;
let retryAttempts = 0;

const fields: Record<EventType, string[]> = {
  inbound_order_created: ["office", "product_id", "product_category", "programme_id", "quantity", "currency", "order_id", "supplier_id", "unit_cost", "total_cost"],
  outbound_order_created: ["office", "product_id", "product_category", "programme_id", "quantity", "currency", "order_id", "delivery_type"],
  stock_threshold_triggered: ["office", "product_id", "product_category", "programme_id", "quantity", "currency", "stock_before", "minimum_stock", "triggering_order_id"],
  direct_stock_edit_rejected: ["office", "product_id", "product_category", "programme_id", "quantity", "currency", "stock_before", "rejection_reason"],
  kit_cost_variance_detected: ["office", "product_id", "product_category", "programme_id", "quantity", "currency", "order_id", "supplier_id", "unit_cost", "historical_unit_cost", "variance_percent", "threshold_percent"],
};
const categories = ["training_kit", "certification", "onboarding_equipment"];

export function validProperties(type: EventType, properties: Record<string, unknown>): boolean {
  if (Object.keys(properties).length !== fields[type].length || fields[type].some((key) => !(key in properties))) return false;
  if (properties.office !== "valencia" && properties.office !== "miami") return false;
  if (properties.currency !== (properties.office === "valencia" ? "EUR" : "USD")) return false;
  if (typeof properties.product_id !== "string" || !properties.product_id || typeof properties.programme_id !== "string" || !properties.programme_id) return false;
  if (typeof properties.product_category !== "string" || !categories.includes(properties.product_category)) return false;
  if (type === "outbound_order_created" && !["allocation", "consumption"].includes(String(properties.delivery_type))) return false;
  if (type === "direct_stock_edit_rejected" && properties.rejection_reason !== "direct_edit_not_allowed") return false;
  if (type === "inbound_order_created" && (typeof properties.supplier_id !== "string" || !properties.supplier_id)) return false;
  if (type === "kit_cost_variance_detected") {
    const current = properties.unit_cost;
    const historical = properties.historical_unit_cost;
    const variance = properties.variance_percent;
    const threshold = properties.threshold_percent;
    if (![current, historical, variance, threshold].every((value) => typeof value === "number" && Number.isFinite(value))) return false;
    if ((historical as number) <= 0 || (current as number) < 0 || (threshold as number) < 0) return false;
    const calculated = ((current as number) - (historical as number)) / (historical as number) * 100;
    if (Math.abs(calculated - (variance as number)) > 1e-6 || Math.abs(variance as number) <= (threshold as number)) return false;
    if (typeof properties.supplier_id !== "string" || !properties.supplier_id) return false;
  }
  return fields[type].every((key) => {
    const value = properties[key];
    if (["quantity", "stock_before", "minimum_stock"].includes(key)) {
      const minimum = key === "minimum_stock" ? 1 : key === "quantity" && type !== "stock_threshold_triggered" ? 1 : 0;
      return typeof value === "number" && Number.isInteger(value) && value >= minimum;
    }
    if (["unit_cost", "total_cost", "historical_unit_cost", "variance_percent", "threshold_percent"].includes(key)) {
      return typeof value === "number" && Number.isFinite(value) && (key === "variance_percent" || value >= 0);
    }
    return typeof value === "string" && value.length > 0;
  });
}

function endpoint(): string | null {
  return process.env.NEXT_PUBLIC_TELEMETRY_ENDPOINT?.trim() || null;
}

async function flush(): Promise<void> {
  if (timer) clearTimeout(timer);
  timer = null;
  const url = endpoint();
  if (!url || queue.length === 0) return;
  const token = localStorage.getItem(AUTH_TOKEN_KEY);
  if (!token) {
    // Do not retain events across accounts or send them without an authenticated identity.
    queue = [];
    return;
  }
  const batch = queue.splice(0, MAX_BATCH_SIZE);
  try {
    const response = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
      body: JSON.stringify({ events: batch }),
      keepalive: true,
    });
    if (!response.ok && response.status >= 500) {
      queue = [...batch, ...queue].slice(0, MAX_QUEUE_SIZE);
      retryAttempts += 1;
    } else if (response.ok) {
      retryAttempts = 0;
    }
  } catch {
    queue = [...batch, ...queue].slice(0, MAX_QUEUE_SIZE);
    retryAttempts += 1;
  }
  if (queue.length) {
    const backoff = Math.min(FLUSH_INTERVAL_MS * 2 ** Math.min(retryAttempts, 6), 5 * 60_000);
    timer = setTimeout(() => void flush(), backoff);
  }
}

/** Capture allowlisted inventory events only; values must come from confirmed API data. */
export function track(eventType: EventType, properties: Record<string, unknown>): void {
  if (typeof window === "undefined" || !validProperties(eventType, properties)) return;
  sessionId ??= crypto.randomUUID();
  if (queue.length >= MAX_QUEUE_SIZE) queue.shift();
  queue.push({
    event_id: crypto.randomUUID(),
    timestamp: new Date().toISOString(),
    session_id: sessionId,
    // The current account API exposes email but no approved pseudonymous ID; omit identity.
    user_id: null,
    event_type: eventType,
    schemaVersion: "1.0.0",
    // No backend request correlation ID is available at capture time.
    requestId: null,
    properties: properties as Record<string, string | number>,
  });
  if (queue.length >= MAX_BATCH_SIZE) void flush();
  else if (!timer) timer = setTimeout(() => void flush(), FLUSH_INTERVAL_MS);
}

if (typeof document !== "undefined") {
  document.addEventListener("visibilitychange", () => {
    // fetch with keepalive supports the Bearer header; sendBeacon cannot set one.
    if (document.visibilityState === "hidden" && queue.length && endpoint()) void flush();
  });
}
