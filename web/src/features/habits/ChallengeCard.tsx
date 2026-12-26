import { Notice, SectionCard, StaticTable, StatusChip } from "@nyxon/nasim";
import type { ReactNode } from "react";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import type { Challenge } from "./api";

const h = t.habits;
const TONES = { coming: "info", running: "success", over: "neutral" } as const;

export function ChallengeCard({ row, actions, showsTable }: { row: Challenge; actions?: ReactNode; showsTable: boolean }) {
	const unit = h.units[row.metric];
	return (
		<SectionCard level={3} title={row.title} actions={actions} description={fill(h.range, { from: row.starts, to: row.ends })}>
			<div className="flex flex-col gap-3">
				<div className="flex flex-wrap items-center gap-2 text-sm">
					<StatusChip size="sm" tone={TONES[row.state]} label={h.states[row.state]} />
					<span>{h.metrics[row.metric]}</span>
					{row.goal ? <span className="text-muted">{fill(h.goalOf, { n: formatNumber(row.goal), unit })}</span> : null}
					<span className="text-muted">{fill(h.members, { n: formatNumber(row.members) })}</span>
				</div>
				{row.description ? <p className="whitespace-pre-line text-sm text-muted">{row.description}</p> : null}
				{!showsTable ? null : row.table.length === 0 ? <Notice tone="info">{h.tableNone}</Notice> : (
					<StaticTable
						caption={fill(h.table, { title: row.title })}
						columns={[h.name, { header: h.score, align: "end" }, { header: h.place, align: "end" }]}
						rows={row.table.map((one, index) => ({
							id: String(index),
							cells: [
								<span key="name" className={one.me ? "font-bold" : undefined}>{one.me ? fill(h.me, { name: one.name }) : one.name}</span>,
								<span key="score" className="tabular-nums">{`${formatNumber(one.score)} ${unit}`}{one.reached ? <span className="ms-2 text-xs text-accent">{h.reached}</span> : null}</span>,
								formatNumber(one.place),
							],
						}))}
					/>
				)}
			</div>
		</SectionCard>
	);
}
