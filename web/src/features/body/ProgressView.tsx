import { AreaChart, Collapsible, EmptyState, ImageViewer, KeyValueList, RowActions, SectionCard, StatCard, StatusChip } from "@nyxon/nasim";
import { type ReactNode, useState } from "react";
import { formatNumber } from "@/shared/format";
import { ScrollChips } from "@/shared/ScrollChips";
import { fill, t } from "@/strings";
import { type BodyProfile, type Measurement, photoUrl, type Progress, type Size, SIZES, unitOf, withUnit } from "./api";
import { axis } from "./axis";
import { CompareCard } from "./CompareCard";

const b = t.body;
const OPEN = 2; // measurements shown in full; the older ones open on a press

export function ProfileFacts({ profile }: { profile: BodyProfile }) {
	const value = (text: string | null) => text ?? b.unknown;
	return (
		<KeyValueList
			layout="grid"
			items={[
				{ label: b.gender, value: profile.gender === null ? b.unknown : profile.gender === "MALE" ? b.male : b.female },
				{ label: b.age, value: profile.age === null ? b.unknown : fill(b.years, { n: formatNumber(profile.age) }) },
				{ label: b.height, value: profile.height_cm === null ? b.unknown : formatNumber(profile.height_cm) },
				{ label: b.goal, value: value(profile.goal) },
				{ label: b.job, value: value(profile.job) },
				{ label: b.injuries, value: value(profile.injuries) },
				!!profile.description && { label: b.description, value: <span className="whitespace-pre-line">{profile.description}</span> },
			]}
		/>
	);
}

type Props = {
	data: Progress;
	base: "/api/admin" | "/api/me";
	/** The coach's menu on a measurement; the student has none. */
	onEdit?: (row: Measurement) => void;
	onDelete?: (row: Measurement) => void;
	action?: ReactNode;
};

/** What the numbers say, then the numbers, then the pictures: for the coach and the student alike. */
export function ProgressView({ data, base, onEdit, onDelete, action }: Props) {
	const rows = data.measurements;
	const measured = SIZES.filter((size) => rows.some((row) => row[size] !== null));
	const [picked, setPicked] = useState<Size>("weight");
	const [zoomed, setZoomed] = useState<{ src: string; title: string } | null>(null);
	const size = measured.includes(picked) ? picked : measured[0];
	if (!size) return <SectionCard title={b.measurements} actions={action}><EmptyState title={b.none} description={b.noneHint} /></SectionCard>;
	const newest = [...rows].reverse();
	const list = (some: Measurement[]) => (
		<ul className="flex flex-col gap-3">
			{some.map((row) => (
		<li key={row.id} className="flex flex-col gap-3 rounded-field border border-border p-4">
			<div className="flex items-center justify-between gap-2">
				<h3 className="flex items-center gap-2 font-semibold tabular-nums">{row.date}{row.by_student && onEdit ? <StatusChip size="sm" tone="info" label={b.byStudent} /> : null}</h3>
				{onEdit && onDelete ? <RowActions label={fill(t.workouts.actionsOf, { name: row.date })} items={[{ id: "edit", label: b.editOne }, { id: "delete", label: t.common.delete, tone: "danger" }]} onAction={(id) => (id === "edit" ? onEdit(row) : onDelete(row))} /> : null}
			</div>
			<dl className="grid grid-cols-3 gap-x-4 gap-y-2 text-sm sm:grid-cols-5 lg:grid-cols-7">
				{SIZES.map((one) => row[one] === null ? null : <div key={one}><dt className="text-xs text-muted">{b.fields[one]}</dt><dd className="font-medium tabular-nums">{formatNumber(row[one])}</dd></div>)}
			</dl>
			{row.photos.length > 0 ? (
				<div className="flex gap-2">
					{row.photos.map((photo) => {
						const src = photoUrl(base, row.id, photo);
						const title = fill(b.photoOf, { n: formatNumber(photo.slot), date: row.date });
						return (
							<button key={photo.slot} type="button" aria-label={title} className="overflow-hidden rounded-field border border-border outline-none focus-visible:ring-2 focus-visible:ring-accent" onClick={() => setZoomed({ src, title })}>
								<img src={src} alt="" loading="lazy" className="h-32 w-24 object-cover" />
							</button>
						);
					})}
				</div>
			) : null}
		</li>
			))}
		</ul>
	);
	return (
		<div className="flex flex-col gap-4">
			<div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
				{(["weight", "waist", "chest", "biceps"] as const).filter((one) => measured.includes(one)).map((one) => <Latest key={one} size={one} rows={rows} />)}
			</div>
			<SectionCard title={fill(b.chart, { field: b.fields[size] })}>
				<div className="flex flex-col gap-4">
					<ScrollChips inset="card" label={b.chartPick} value={size} onChange={(value) => setPicked(value as Size)} options={measured.map((one) => ({ value: one, label: b.fields[one] }))} />
					<SizeChart size={size} rows={rows} />
				</div>
			</SectionCard>
			{rows.length > 1 ? <CompareCard name={data.name} rows={rows} /> : null}
			<SectionCard title={b.measurements} actions={action}>
				<div className="flex flex-col gap-3">
					{list(newest.slice(0, OPEN))}
					{newest.length > OPEN ? <Collapsible title={fill(b.older, { n: formatNumber(newest.length - OPEN) })}>{list(newest.slice(OPEN))}</Collapsible> : null}
				</div>
			</SectionCard>
			{zoomed ? <ImageViewer isOpen onOpenChange={(isOpen) => !isOpen && setZoomed(null)} src={zoomed.src} title={zoomed.title} /> : null}
		</div>
	);
}

const valuesOf = (rows: Measurement[], size: Size) => rows.map((row) => row[size]).filter((value): value is number => value !== null);

function Latest({ size, rows }: { size: Size; rows: Measurement[] }) {
	const values = valuesOf(rows, size);
	const first = values[0]!;
	const last = values.at(-1)!;
	const change = Math.round((last - first) * 10) / 10;
	const signed = `${change > 0 ? "+" : change < 0 ? "−" : ""}${formatNumber(Math.abs(change))}`;
	return <StatCard label={`${b.fields[size]} (${unitOf(size)})`} value={formatNumber(last)} hint={values.length > 1 ? `${b.change}: ${signed}` : undefined} />;
}

function SizeChart({ size, rows }: { size: Size; rows: Measurement[] }) {
	const measured = rows.filter((row) => row[size] !== null);
	const values = valuesOf(rows, size);
	if (values.length < 2) return <p className="text-sm text-muted">{b.chartEmpty}</p>;
	const every = Math.ceil(measured.length / 5);
	// A few kilos vanish on an axis from zero, so it starts just under the smallest value and says so.
	const lines = axis(Math.min(...values), Math.max(...values));
	const from = lines[0]!;
	return (
		<AreaChart
			title={fill(b.chart, { field: b.fields[size] })}
			summary={fill(b.chartSummary, { field: b.fields[size], first: withUnit(values[0]!, size), last: withUnit(values.at(-1)!, size) })}
			empty={b.chartEmpty}
			ticks={measured.map((row, index) => ({ key: String(row.id), label: index % every === 0 ? row.date.slice(2) : "", title: row.date }))}
			series={[{ key: size, label: b.fields[size], points: values.map((value) => ({ value: value - from, text: withUnit(value, size) })) }]}
			note={fill(b.chartScale, { from: withUnit(from, size) })}
			yTicks={lines.map((value) => ({ value: value - from, label: formatNumber(value) }))}
			table={{ showLabel: b.showTable, label: fill(b.chart, { field: b.fields[size] }), stepHeader: b.date }}
		/>
	);
}
