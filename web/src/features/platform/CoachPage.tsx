import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { BottomSheet, Button, ConfirmDialog, CopyField, EmptyState, ErrorState, KeyValueList, LtrText, Notice, NumberField, PageHeader, PageSkeleton, SectionCard, SelectField, StatusChip, TextField } from "@nyxon/nasim";
import { useState } from "react";
import { AmountField } from "@/shared/AmountField";
import { formatNumber, formatToman } from "@/shared/format";
import { fill, t } from "@/strings";
import { act, type CoachView, coachQuery, dropDomain, overviewQuery, PLATFORM, type PlatformPayment, plansQuery } from "./api";
import { CoachForm } from "./CoachForm";
import { PaymentCheck } from "./PaymentCheck";
import { daysText, PAYMENT_TONE, StandingChip } from "./standing";

const p = t.platform;
type Sheet = "edit" | "gift" | "record" | "invite";
type Question = "suspend" | "domain" | "drop" | "newInvite";

/** One coach, as their owner sees them: standing, address, bots, money and history; never their athletes. */
export function CoachPage({ id }: { id: number }) {
	const queryClient = useQueryClient();
	const { data: row, isPending, isError, refetch } = useQuery(coachQuery(id));
	const domain = useQuery(overviewQuery).data?.domain ?? "";
	const [sheet, setSheet] = useState<Sheet | null>(null);
	const [question, setQuestion] = useState<Question | null>(null);
	const [paying, setPaying] = useState<PlatformPayment | null>(null);
	const refresh = () => queryClient.invalidateQueries({ queryKey: PLATFORM });
	const run = useMutation({
		mutationFn: ({ what, reason }: { what: Question | "build" | "resume"; reason?: string }): Promise<unknown> =>
			what === "drop" ? dropDomain(id) : act(id, what === "newInvite" ? "invite" : what, what === "suspend" ? { reason } : undefined),
		// The invite's link is shown once and never kept.
		gcTime: 0,
		onSuccess: (_, { what }) => { if (what === "newInvite") setSheet("invite"); return refresh(); },
		onSettled: () => setQuestion(null),
	});
	if (isPending) return <PageSkeleton />;
	if (isError) return <ErrorState as="h1" onRetry={() => void refetch()} />;
	const asks: Record<Question, { title: string; body: string; label: string; danger?: boolean }> = {
		suspend: { title: p.suspend, body: p.suspendHint, label: p.suspend, danger: true },
		domain: { title: p.domainConfirm, body: p.domainConfirmBody, label: p.domainConfirm },
		drop: { title: p.domainDrop, body: p.domainDropBody, label: p.domainDrop, danger: true },
		newInvite: { title: p.newInvite, body: p.newInviteBody, label: p.newInvite },
	};
	const ask = question ? asks[question] : null;
	const invite = run.variables?.what === "newInvite" ? (run.data as { url: string } | undefined)?.url : undefined;
	const isReady = row.state === "READY";
	const close = () => setSheet(null);

	return (
		<div className="flex flex-col gap-4">
			<Link to="/coaches" className="self-start text-sm text-muted underline-offset-4 hover:underline">{p.back}</Link>
			<PageHeader title={row.name} description={<LtrText>{row.host}</LtrText>} actions={<Button variant="secondary" onPress={() => setSheet("edit")}>{p.edit}</Button>} />
			{run.isError ? <Notice tone="danger" role="alert">{run.error.message}</Notice> : null}
			{row.state === "BUILDING" ? (
				<Notice tone="danger" title={p.building}>
					<div className="flex flex-col items-start gap-3">
						<p>{p.buildBody}</p>
						<Button size="sm" isPending={run.isPending} onPress={() => run.mutate({ what: "build" })}>{p.build}</Button>
					</div>
				</Notice>
			) : null}
			<div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-2">
				<SectionCard title={p.plan}>
					<div className="flex flex-col gap-4">
						<KeyValueList items={[
							{ label: p.status, value: <StandingChip row={row} /> },
							{ label: p.plan, value: row.standing.title ?? "—" },
							{ label: p.ends, value: row.standing.ends ? `${row.standing.ends} · ${daysText(row.standing)}` : "—" },
							{ label: p.athletes, value: row.athletes === null ? p.unknown : row.standing.limit === null ? formatNumber(row.athletes) : fill(p.athletesOf, { n: formatNumber(row.athletes), limit: formatNumber(row.standing.limit) }) },
						]} />
						<div className="grid grid-cols-2 gap-2">
							<Button onPress={() => setSheet("record")}>{p.record}</Button>
							<Button variant="secondary" onPress={() => setSheet("gift")}>{p.gift}</Button>
						</div>
					</div>
				</SectionCard>
				<SectionCard title={p.slug}>
					<div className="flex flex-col gap-4">
						<KeyValueList items={[
							row.phone ? { label: p.phone, value: row.phone, ltr: true } : null,
							{ label: p.since, value: row.since },
							{ label: p.bots, value: row.bots.length ? row.bots.map((bot) => <LtrText key={bot.platform} className="block">{`@${bot.username}`}</LtrText>) : p.noBots },
							{ label: p.domain, value: row.domain ? <span className="flex flex-col items-end"><LtrText>{row.domain.host}</LtrText>{row.domain.verified ? null : <span className="text-sm text-muted">{p.domainWaiting}</span>}</span> : p.noDomain },
							row.note ? { label: p.note, value: <span className="whitespace-pre-line">{row.note}</span> } : null,
						]} />
						<div className="flex flex-wrap gap-2">
							{isReady ? <Button size="sm" variant="secondary" onPress={() => window.open(row.url, "_blank", "noopener")}>{p.openPanel}</Button> : null}
							{isReady ? <Button size="sm" variant="secondary" onPress={() => setQuestion("newInvite")}>{p.newInvite}</Button> : null}
							{row.domain && !row.domain.verified ? <Button size="sm" variant="secondary" onPress={() => setQuestion("domain")}>{p.domainConfirm}</Button> : null}
							{row.domain ? <Button size="sm" variant="secondary" onPress={() => setQuestion("drop")}>{p.domainDrop}</Button> : null}
							{isReady ? <Button size="sm" variant="danger-soft" onPress={() => setQuestion("suspend")}>{p.suspend}</Button> : null}
							{row.state === "SUSPENDED" ? <Button size="sm" isPending={run.isPending} onPress={() => run.mutate({ what: "resume" })}>{p.resume}</Button> : null}
						</div>
					</div>
				</SectionCard>
				<SectionCard title={p.payments}>
					{row.payments.length === 0 ? <EmptyState title={p.paymentsNone} /> : (
						<ul className="flex flex-col divide-y divide-border">
							{row.payments.map((payment) => (
								<li key={payment.id} className="flex items-center justify-between gap-3 py-3 first:pt-0 last:pb-0">
									<span className="flex min-w-0 flex-col">
										<span className="font-medium tabular-nums">{formatToman(payment.amount)}</span>
										<span className="text-sm text-muted">{payment.title} · {payment.date}</span>
										{payment.reason ? <span className="text-sm text-muted">{payment.reason}</span> : null}
									</span>
									{payment.state === "WAITING" ? <Button size="sm" onPress={() => setPaying(payment)}>{p.check}</Button> : <StatusChip size="sm" tone={PAYMENT_TONE[payment.state] ?? "warning"} label={p.states[payment.state] ?? payment.state} />}
								</li>
							))}
						</ul>
					)}
				</SectionCard>
				<SectionCard title={p.history}>
					<ul className="flex flex-col gap-3">
						{row.events.map((event, index) => (
							<li key={`${event.date}-${index}`} className="flex flex-col">
								<span>{event.text}</span>
								<span className="text-sm text-muted">{event.date} · {event.actor}</span>
							</li>
						))}
					</ul>
				</SectionCard>
			</div>
			<BottomSheet isOpen={sheet !== null} onOpenChange={(isOpen) => !isOpen && close()} title={sheet ? { edit: p.edit, gift: p.gift, record: p.record, invite: p.newInvite }[sheet] : ""}>
				{sheet === "edit" ? <CoachForm row={row} domain={domain} onClose={close} /> : null}
				{sheet === "gift" ? <GiftForm id={id} onDone={async () => { await refresh(); close(); }} /> : null}
				{sheet === "record" ? <RecordForm row={row} onDone={async () => { await refresh(); close(); }} /> : null}
				{sheet === "invite" && invite ? <div className="flex flex-col gap-4"><Notice tone="info">{p.inviteHint}</Notice><CopyField label={p.inviteLink} value={invite} /></div> : null}
			</BottomSheet>
			<BottomSheet isOpen={paying !== null} onOpenChange={(isOpen) => !isOpen && setPaying(null)} title={fill(p.checkOf, { name: row.name })}>
				{paying ? <PaymentCheck row={paying} onDone={async () => { await refresh(); setPaying(null); }} /> : null}
			</BottomSheet>
			<ConfirmDialog
				isOpen={ask !== null}
				onOpenChange={(isOpen) => !isOpen && setQuestion(null)}
				title={ask?.title ?? ""}
				description={ask?.body}
				confirmLabel={ask?.label}
				tone={ask?.danger ? "danger" : "default"}
				reason={question === "suspend" ? "required" : undefined}
				reasonMinLength={3}
				isPending={run.isPending}
				onConfirm={(reason) => { if (question) run.mutate({ what: question, reason }); }}
			/>
		</div>
	);
}

function GiftForm({ id, onDone }: { id: number; onDone: () => Promise<void> }) {
	const [days, setDays] = useState<number | undefined>();
	const [reason, setReason] = useState("");
	const save = useMutation({ mutationFn: () => act(id, "gift", { days, reason: reason.trim() }), onSuccess: onDone });
	return (
		<div className="flex flex-col gap-4">
			{save.isError ? <Notice tone="danger" role="alert">{save.error.message}</Notice> : null}
			<NumberField label={p.giftDays} value={days} onChange={setDays} minValue={1} maxValue={730} reportWhileTyping hideSteppers />
			<TextField label={p.reason} description={p.reasonHint} value={reason} onChange={setReason} maxLength={200} />
			<Button size="lg" isDisabled={!days || reason.trim().length < 3} isPending={save.isPending} onPress={() => save.mutate()}>{p.gift}</Button>
		</div>
	);
}

function RecordForm({ row, onDone }: { row: CoachView; onDone: () => Promise<void> }) {
	const plans = useQuery(plansQuery).data ?? [];
	const [plan, setPlan] = useState<string | null>(null);
	const [amount, setAmount] = useState<number | undefined>();
	const [reference, setReference] = useState("");
	const save = useMutation({ mutationFn: () => act(row.id, "payments", { plan_id: Number(plan), amount, reference: reference.trim() || null }), onSuccess: onDone });
	return (
		<div className="flex flex-col gap-4">
			<p className="text-sm text-muted">{p.recordHint}</p>
			{save.isError ? <Notice tone="danger" role="alert">{save.error.message}</Notice> : null}
			{plans.length === 0 ? <Notice tone="warning">{p.plansNone}</Notice> : null}
			<SelectField label={p.plan} options={plans.map((item) => ({ value: String(item.id), label: `${item.title} · ${formatToman(item.price)}` }))} value={plan} onChange={(value) => { setPlan(value); setAmount(plans.find((item) => String(item.id) === value)?.price); }} />
			<AmountField label={p.planPrice} value={amount} onChange={setAmount} />
			<TextField label={p.reference} value={reference} onChange={setReference} dir="ltr" maxLength={60} />
			<Button size="lg" isDisabled={!plan || amount === undefined} isPending={save.isPending} onPress={() => save.mutate()}>{p.record}</Button>
		</div>
	);
}
