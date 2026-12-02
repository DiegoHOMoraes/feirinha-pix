import type { PaymentStatus } from "../types";

export function StatusBadge({ status, label }: { status: PaymentStatus; label: string }) {
  return <span className={`badge badge-${status}`}>{label}</span>;
}
