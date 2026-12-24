import { Notice, SectionCard } from "@nyxon/nasim";
import { useEffect, useState } from "react";
import { tv } from "tailwind-variants";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import type { Measurement } from "./api";
import { drawComparison, MAX_DATES } from "./compareChart";

const b = t.body;
const c = b.compare;
const chip = tv({
	base: "min-h-9 rounded-full border px-4 text-sm tabular-nums outline-none transition-colors focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-50",
	variants: { on: { true: "border-accent bg-accent font-semibold text-accent-foreground", false: "border-border hover:bg-surface-secondary" } },
});

/** The picked days side by side, as a picture to save and send. What is on the screen is the file itself. */
export function CompareCard({ name, rows }: { name: string; rows: Measurement[] }) {
	const [picked, setPicked] = useState<ReadonlySet<number>>(() => new Set([rows[0]!.id, rows.at(-1)!.id]));
	const [image, setImage] = useState<string | null>(null);
	const [failed, setFailed] = useState(false);
	const chosen = rows.filter((row) => picked.has(row.id));
	const enough = chosen.length > 1;
	const dates = chosen.map((row) => row.date).join("، ");
	const drawn = JSON.stringify([name, chosen]);

	useEffect(() => {
		const [title, days] = JSON.parse(drawn) as [string, Measurement[]];
		if (days.length < 2) return;
		let url: string | null = null;
		let gone = false;
		setFailed(false);
		drawComparison(days, { title, units: c.units, fields: b.fields }).then(
			(blob) => {
				if (gone) return;
				url = URL.createObjectURL(blob);
				setImage(url);
			},
			() => !gone && setFailed(true),
		);
		return () => {
			gone = true;
			if (url) URL.revokeObjectURL(url);
		};
	}, [drawn]);

	const toggle = (id: number) =>
		setPicked((now) => {
			const next = new Set(now);
			if (!next.delete(id)) next.add(id);
			return next;
		});
	return (
		<SectionCard title={c.title} description={fill(c.hint, { n: formatNumber(MAX_DATES) })}>
			<div className="flex flex-col gap-4">
				<div role="group" aria-label={c.dates} className="flex flex-wrap gap-2">
					{rows.map((row) => {
						const on = picked.has(row.id);
						return <button key={row.id} type="button" aria-pressed={on} disabled={!on && chosen.length >= MAX_DATES} className={chip({ on })} onClick={() => toggle(row.id)}>{row.date}</button>;
					})}
				</div>
				{failed ? <Notice tone="danger" role="alert">{c.failed}</Notice> : null}
				{!enough ? <p className="text-sm text-muted">{c.pickMore}</p> : image ? (
					<>
						<div className="overflow-x-auto rounded-field border border-border">
							<img src={image} alt={fill(c.alt, { name, dates })} className="h-auto w-full min-w-[44rem]" />
						</div>
						<div className="flex flex-wrap items-center gap-3">
							<a href={image} download={`${fill(c.file, { name, dates: chosen.map((row) => row.iso).join("_") })}.png`} className="inline-flex min-h-10 items-center rounded-field bg-accent px-4 text-sm font-medium text-accent-foreground outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-background">{c.download}</a>
							<p className="text-xs text-muted sm:hidden">{c.hold}</p>
						</div>
					</>
				) : null}
			</div>
		</SectionCard>
	);
}
