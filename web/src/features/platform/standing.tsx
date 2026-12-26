import { StatusChip } from "@nyxon/nasim";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import type { CoachRow, Standing } from "./api";

const p = t.platform;

export function daysText(standing: Standing): string {
	const left = standing.days_left;
	if (left === null) return "";
	return left > 0 ? fill(p.left, { n: formatNumber(left) }) : left === 0 ? p.lastDay : fill(p.ago, { n: formatNumber(-left) });
}

export function StandingChip({ row }: { row: Pick<CoachRow, "state" | "standing"> }) {
	const { access, late, days_left } = row.standing;
	if (row.state === "BUILDING") return <StatusChip size="sm" tone="danger" label={p.building} />;
	if (access !== "open") return <StatusChip size="sm" tone="danger" label={p.access[access] ?? access} />;
	if (late) return <StatusChip size="sm" tone="warning" label={p.late} />;
	return <StatusChip size="sm" tone={days_left !== null && days_left <= 7 ? "warning" : "success"} label={p.access.open ?? ""} />;
}

export const PAYMENT_TONE: Record<string, "warning" | "success" | "danger"> = { WAITING: "warning", APPROVED: "success", REJECTED: "danger" };
