import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BottomSheet, Button, CopyField, EmptyState, ErrorState, Notice, PageHeader, PageSkeleton, SectionCard, StatusChip, UsageBar } from "@nyxon/nasim";
import { useState } from "react";
import { FilePick } from "@/shared/FilePick";
import { formatNumber, formatToman } from "@/shared/format";
import { fill, t } from "@/strings";
import { payPlanOnline, type Plan, sendReceipt, type Subscription, subscriptionQuery } from "./api";
import { planLine } from "./PlansTab";
import { daysText, PAYMENT_TONE, StandingChip } from "./standing";

const s = t.subscription;

/** A coach's own subscription: what is left, what to buy, and where each receipt stands. */
export function SubscriptionPage({ payment }: { payment?: "paid" | "failed" | "waiting" }) {
	const { data, isPending, isError, refetch } = useQuery({ ...subscriptionQuery, refetchInterval: (query) => (query.state.data?.waiting ? 30_000 : false) });
	const [plan, setPlan] = useState<Plan | null>(null);
	if (isPending) return <PageSkeleton />;
	if (isError) return <ErrorState as="h1" onRetry={() => void refetch()} />;
	const { standing, athletes } = data;
	const canBuy = data.sales_open;
	return (
		<div className="flex flex-col gap-4">
			<PageHeader title={s.title} description={s.hint} />
			{standing.access === "closed" ? <Notice tone="danger">{s.closed}</Notice> : standing.access === "read_only" ? <Notice tone="danger">{s.readOnly}</Notice> : standing.late ? <Notice tone="warning">{fill(s.late, { date: data.read_only_on ?? "" })}</Notice> : null}
			{payment ? <Notice tone={payment === "paid" ? "success" : payment === "failed" ? "danger" : "info"} role="status">{s.back[payment]}</Notice> : null}
			{data.waiting ? <Notice tone="info" role="status">{s.waiting}</Notice> : null}
			<div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-2">
				<SectionCard title={s.now} actions={<StandingChip row={{ state: "READY", standing }} />}>
					<div className="flex flex-col gap-4">
						<div className="flex flex-col gap-1">
							<span className="text-2xl font-bold">{daysText(standing) || "—"}</span>
							<span className="text-sm text-muted">{[standing.title, standing.ends ? fill(s.until, { date: standing.ends }) : ""].filter(Boolean).join(" · ")}</span>
						</div>
						<UsageBar label={s.used} used={athletes} total={standing.limit} valueText={standing.limit === null ? formatNumber(athletes) : fill(t.platform.athletesOf, { n: formatNumber(athletes), limit: formatNumber(standing.limit) })} />
					</div>
				</SectionCard>
				<SectionCard title={s.renew} description={canBuy ? s.renewHint : undefined}>
					{canBuy && data.plans.length ? (
						<ul className="flex flex-col gap-3">
							{data.plans.map((item) => (
								<li key={item.id} className="flex items-center justify-between gap-3 rounded-field border border-border p-4">
									<span className="flex min-w-0 flex-col gap-1">
										<span className="font-medium">{item.title}</span>
										{item.description ? <span className="text-sm">{item.description}</span> : null}
										<span className="text-sm text-muted">{planLine(item)}</span>
										<span className="font-bold tabular-nums">{formatToman(item.price)}</span>
									</span>
									<Button size="sm" isDisabled={data.waiting} aria-label={`${s.choose} ${item.title}`} onPress={() => setPlan(item)}>{s.choose}</Button>
								</li>
							))}
						</ul>
					) : <EmptyState title={canBuy ? s.noPlans : s.closedSales} description={data.support ? fill(s.contact, { support: `\u2068${data.support}\u2069` }) : s.contactPlain} />}
				</SectionCard>
				<SectionCard title={s.payments} className="lg:col-span-2">
					{data.payments.length === 0 ? <EmptyState title={s.paymentsNone} /> : (
						<ul className="flex flex-col divide-y divide-border">
							{data.payments.map((row) => (
								<li key={row.id} className="flex items-center justify-between gap-3 py-3 first:pt-0 last:pb-0">
									<span className="flex min-w-0 flex-col">
										<span className="font-medium">{row.title}</span>
										<span className="text-sm text-muted">{formatToman(row.amount)} · {row.date}</span>
										{row.reason ? <span className="text-sm text-muted">{row.reason}</span> : null}
									</span>
									<StatusChip size="sm" tone={PAYMENT_TONE[row.state] ?? "warning"} label={t.platform.states[row.state] ?? row.state} />
								</li>
							))}
						</ul>
					)}
				</SectionCard>
			</div>
			<BottomSheet isOpen={plan !== null} onOpenChange={(isOpen) => !isOpen && setPlan(null)} title={plan ? fill(s.payTitle, { title: plan.title }) : ""}>
				{plan ? <Pay key={plan.id} plan={plan} data={data} onDone={() => setPlan(null)} /> : null}
			</BottomSheet>
		</div>
	);
}

function Pay({ plan, data, onDone }: { plan: Plan; data: Subscription; onDone: () => void }) {
	const queryClient = useQueryClient();
	const [file, setFile] = useState<File | null>(null);
	const send = useMutation({
		mutationFn: (receipt: File) => sendReceipt(plan.id, receipt),
		onSuccess: async () => { await queryClient.invalidateQueries({ queryKey: subscriptionQuery.queryKey }); onDone(); },
	});
	const bank = useMutation({ mutationFn: () => payPlanOnline(plan.id), onSuccess: ({ url }) => window.location.assign(url) });
	const isOnline = data.online && plan.price > 0;
	return (
		<div className="flex flex-col gap-4">
			{bank.isError ? <Notice tone="danger" role="alert">{bank.error.message}</Notice> : null}
			{isOnline ? (
				<>
					<p className="text-sm text-muted">{formatToman(plan.price)} · {s.onlineHint}</p>
					<Button size="lg" isPending={bank.isPending || bank.isSuccess} onPress={() => bank.mutate()}>{s.online}</Button>
				</>
			) : null}
			{data.card_number ? <>
			{isOnline ? <div className="flex items-center gap-3 text-sm text-muted before:h-px before:flex-1 before:bg-separator after:h-px after:flex-1 after:bg-separator">{s.or}</div> : null}
			{send.isError ? <Notice tone="danger" role="alert">{send.error.message}</Notice> : null}
			<p>{fill(s.payStep, { amount: formatToman(plan.price) })}</p>
			<CopyField label={s.card} value={data.card_number} />
			{data.card_name ? <p className="text-sm text-muted">{fill(s.cardOf, { name: data.card_name })}</p> : null}
			<FilePick label={s.receipt} file={file} onChange={setFile} accept="image/jpeg,image/png,image/webp" />
			<Button size="lg" variant={isOnline ? "secondary" : "primary"} isDisabled={!file} isPending={send.isPending} onPress={() => { if (file) send.mutate(file); }}>{s.send}</Button>
			</> : null}
		</div>
	);
}
