import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Button, EmptyState, ErrorState, PageHeader, PageSkeleton, StatusChip } from "@nyxon/nasim";
import { useState } from "react";
import { Appear } from "@/shared/Appear";
import { formatToman } from "@/shared/format";
import { ScrollChips } from "@/shared/ScrollChips";
import { t } from "@/strings";
import { registrationsQuery } from "./api";
import { RegistrationDialog } from "./RegistrationDialog";
import { ORDER_TONE } from "./tone";

const s = t.site;

export function SiteRegistrationsPage() {
	const [tab, setTab] = useState("waiting");
	const [open, setOpen] = useState<number | null>(null);
	const { data, isPending, isError, refetch } = useQuery(registrationsQuery(tab === "waiting"));
	return (
		<div className="flex flex-col gap-4">
			<PageHeader title={s.title} description={s.hint} actions={<Link to="/catalog" className="text-sm text-accent underline">{t.catalog.title}</Link>} />
			<ScrollChips label={s.title} value={tab} onChange={setTab} options={[{ value: "waiting", label: s.waiting }, { value: "all", label: s.all }]} />
			<Appear id={tab}>{isPending ? <PageSkeleton /> : isError ? <ErrorState onRetry={() => void refetch()} /> : data.length === 0 ? <EmptyState title={s.none} /> : (
				<ul className="flex flex-col gap-3">
					{data.map((row) => (
						<li key={row.id} className="flex flex-wrap items-center justify-between gap-3 rounded-field border border-border bg-surface p-4">
							<div className="flex min-w-0 flex-col">
								<span className="font-medium">{row.name}</span>
								<span className="text-sm text-muted">{[row.form, row.date].filter(Boolean).join(" · ")}</span>
								{row.product ? <span className="text-sm text-muted">{row.product}{row.amount ? ` · ${formatToman(row.amount)}` : ""}</span> : null}
							</div>
							<div className="flex flex-wrap items-center gap-2">
								{row.imported ? <StatusChip size="sm" tone="neutral" label={s.imported} /> : null}
								{row.confirmed ? null : <StatusChip size="sm" tone="warning" label={s.unconfirmed} />}
								{row.order_status ? <StatusChip size="sm" tone={ORDER_TONE[row.order_status]} label={row.order_label ?? ""} /> : null}
								<Button size="sm" variant="secondary" aria-label={`${s.open} ${row.name}`} onPress={() => setOpen(row.id)}>{s.open}</Button>
							</div>
						</li>
					))}
				</ul>
			)}</Appear>
			{open !== null ? <RegistrationDialog id={open} onClose={() => setOpen(null)} /> : null}
		</div>
	);
}
