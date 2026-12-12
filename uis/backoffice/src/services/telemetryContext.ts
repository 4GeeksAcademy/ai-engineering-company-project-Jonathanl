let authenticatedUserId: string | null = null;

export function setTelemetryUserId(userId: string | null): void {
  authenticatedUserId = userId;
}

export function getTelemetryUserId(): string | null {
  return authenticatedUserId;
}