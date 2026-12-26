import { StatusChip } from "@nyxon/nasim";
import { t } from "@/strings";
import { type CheckIn, SCORES, type ScoreKey } from "./api";

const c = t.checkin;

/** Stress is the one where more is worse. */
function tone(key: ScoreKey, value: number) {
	const good = key === "stress" ? 6 - value : value;
	return good >= 4 ? "success" : good === 3 ? "neutral" : good === 2 ? "warning" : "danger";
}

export function ScoreRow({ row }: { row: CheckIn }) {
	return (
		<ul className="flex flex-wrap gap-2">
			{SCORES.map((key) => <li key={key}><StatusChip size="sm" tone={tone(key, row[key])} label={`${c.fields[key]}: ${c.levels[key][row[key] - 1]}`} /></li>)}
		</ul>
	);
}
