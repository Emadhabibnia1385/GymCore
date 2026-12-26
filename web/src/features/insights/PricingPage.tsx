import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Button, ConfirmDialog, EmptyState, ErrorState, Notice, NumberField, PageHeader, PageSkeleton, SectionCard, StatusChip, TrendChip } from "@nyxon/nasim";
import { useState } from "react";
import { NextPriceSheet, type PriceTarget } from "@/features/payments";
import { AmountField } from "@/shared/AmountField";
import { formatNumber, formatToman } from "@/shared/format";
import { fill, t } from "@/strings";
import { type Advice, applyPrice, type Pricing, pricingQuery, savePricing } from "./api";
import { MoneyTabs } from "./MoneyTabs";
import { Simulator } from "./Simulator";

const p = t.insights.pricing;
const TONES = { RAISE: "success", HOLD: "warning", FEW_DATA: "neutral" } as const;
const sizeOf = (row: Advice) => fill(row.term ? p.days : p.sessions, { n: formatNumber(row.size) });

export function PricingPage() {
	const { data, isPending, isError, refetch } = useQuery(pricingQuery);
	if (isPending) return <PageSkeleton />;
	if (isError) return <ErrorState as="h1" onRetry={() => void refetch()} />;
	return (
		<div className="flex flex-col gap-4">
			<PageHeader title={p.title} description={p.hint} />
			<MoneyTabs current="pricing" />
			{data.classes.length === 0 ? <EmptyState title={p.none} description={p.noneHint} /> : (
				<ul className="grid grid-cols-1 items-start gap-4 xl:grid-cols-2">{data.classes.map((row) => <li key={row.class_type_id} className="min-w-0"><AdviceCard advice={row} /></li>)}</ul>
			)}
			<div className="grid grid-cols-1 items-start gap-4 xl:grid-cols-2">
				<GoalCard key={`${data.goal}-${data.inflation}`} data={data} />
				{data.base && data.base.income > 0 ? <Simulator base={data.base} /> : null}
			</div>
		</div>
	);
}

function AdviceCard({ advice }: { advice: Advice }) {
	const queryClient = useQueryClient();
	const [asking, setAsking] = useState(false);
	const [target, setTarget] = useState<PriceTarget | null>(null);
	const suggested = advice.suggested;
	const apply = useMutation({
		mutationFn: (price: number) => applyPrice({ class_type_id: advice.class_type_id, price }),
		onSettled: () => setAsking(false),
		onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin"] }),
	});
	return (
		<SectionCard title={advice.title} description={fill(p.active, { n: formatNumber(advice.active) })} actions={<StatusChip size="sm" tone={TONES[advice.verdict]} label={advice.verdict_label} />}>
			<div className="flex flex-col gap-4">
				<div className="flex flex-wrap items-end justify-between gap-4">
					<Figure label={fill(p.current, { size: sizeOf(advice) })} amount={advice.price} />
					{suggested === null ? null : <span className="flex items-end gap-2"><Figure label={p.suggested} amount={suggested} strong /><TrendChip change={advice.percent / 100} /></span>}
				</div>
				<ul className="flex list-disc flex-col gap-1 ps-5 text-sm text-muted">{advice.why.map((reason) => <li key={reason}>{reason}</li>)}</ul>
				{apply.isError ? <Notice tone="danger" role="alert">{apply.error.message}</Notice> : null}
				{apply.isSuccess ? <Notice tone="success" role="status">{apply.data.message}</Notice> : null}
				{suggested === null || advice.active === 0 ? null : <Button onPress={() => setAsking(true)}>{p.apply}</Button>}
				{advice.cheap.length > 0 ? (
					<div className="flex flex-col gap-2">
						<h3 className="text-sm font-medium">{p.cheap} <span className="font-normal text-muted">({fill(p.cheapHint, { size: sizeOf(advice) })})</span></h3>
						<ul className="flex flex-col gap-2">
							{advice.cheap.map((row) => (
								<li key={row.course_id} className="flex flex-wrap items-center justify-between gap-2 rounded-field border border-border p-3">
									<span className="flex flex-col"><Link to="/courses/$id" params={{ id: String(row.course_id) }} className="font-medium underline-offset-4 hover:underline">{row.student}</Link><span className="text-sm text-muted">{formatToman(row.price)}</span></span>
									<Button size="sm" variant="secondary" aria-label={`${p.setPrice} ${row.student}`} onPress={() => setTarget({ courseId: row.course_id, name: row.student, tuition: row.tuition, gymFee: row.gym_fee, term: advice.term })}>{p.setPrice}</Button>
								</li>
							))}
						</ul>
					</div>
				) : null}
			</div>
			<NextPriceSheet target={target} onClose={() => setTarget(null)} />
			{suggested === null ? null : <ConfirmDialog isOpen={asking} onOpenChange={setAsking} title={fill(p.applyTitle, { amount: formatToman(suggested), title: advice.title })} description={p.applyBody} confirmLabel={p.apply} isPending={apply.isPending} onConfirm={() => apply.mutate(suggested)} />}
		</SectionCard>
	);
}

function Figure({ label, amount, strong }: { label: string; amount: number; strong?: boolean }) {
	return (
		<span className="flex flex-col">
			<span className="text-sm text-muted">{label}</span>
			<span className={`text-lg font-semibold tabular-nums ${strong ? "text-accent" : ""}`}>{formatToman(amount)}</span>
		</span>
	);
}

function GoalCard({ data }: { data: Pricing }) {
	const queryClient = useQueryClient();
	const [goal, setGoal] = useState<number | undefined>(data.goal || undefined);
	const [inflation, setInflation] = useState<number | undefined>(data.inflation || undefined);
	const save = useMutation({ mutationFn: () => savePricing({ goal: goal ?? 0, inflation: inflation ?? 0 }), onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin", "finance"] }) });
	const plan = data.plan;
	return (
		<SectionCard title={p.goalTitle}>
			<div className="flex flex-col gap-4">
				{save.isError ? <Notice tone="danger" role="alert">{save.error.message}</Notice> : null}
				<AmountField label={p.goal} value={goal} onChange={setGoal} />
				<NumberField label={p.inflation} description={p.inflationHint} value={inflation} onChange={setInflation} minValue={0} maxValue={300} hideSteppers reportWhileTyping />
				<Button isPending={save.isPending} isDisabled={(goal ?? 0) === data.goal && (inflation ?? 0) === data.inflation} onPress={() => save.mutate()}>{t.common.save}</Button>
				{data.base ? <p className="text-sm">{fill(p.now, { amount: formatToman(data.base.net) })}</p> : <p className="text-sm text-muted">{p.noBase}</p>}
				{plan ? (plan.gap === 0 ? <Notice tone="success">{p.reached}</Notice> : (
					<Notice tone="info" title={fill(p.gap, { amount: formatToman(plan.gap) })}>
						<ul className="flex flex-col">
							{plan.price_percent === null ? null : <li>{fill(p.byPrice, { n: formatNumber(plan.price_percent) })}</li>}
							{plan.students === null ? null : <li>{fill(p.byStudents, { n: formatNumber(plan.students) })}</li>}
						</ul>
					</Notice>
				)) : null}
			</div>
		</SectionCard>
	);
}
