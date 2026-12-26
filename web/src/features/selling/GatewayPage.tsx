import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Button, ConfirmDialog, EmptyState, ErrorState, LtrText, Notice, PageHeader, PageSkeleton, SectionCard, SelectField, StatusChip, SwitchField, TextField } from "@nyxon/nasim";
import { useState } from "react";
import { formatToman } from "@/shared/format";
import { fill, t } from "@/strings";
import { askGateway, connectGateway, disconnectGateway, type Gateway, type GatewayName, gatewayQuery, type OnlineRow, onlinePaymentsQuery, switchGateway } from "./api";
import { ONLINE_TONE } from "./tone";

const g = t.gateway;

/** The coach's own bank gateway: connect it, switch it on, and see what came through it. */
export function GatewayPage() {
	const { data, isPending, isError, refetch } = useQuery(gatewayQuery);
	if (isPending) return <PageSkeleton />;
	if (isError) return <ErrorState as="h1" onRetry={() => void refetch()} />;
	return (
		<div className="flex flex-col gap-4">
			<PageHeader title={g.title} description={g.hint} />
			<div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-2">
				<Connection data={data} />
				<Recent />
			</div>
		</div>
	);
}

function Connection({ data }: { data: Gateway }) {
	const queryClient = useQueryClient();
	const put = (saved: Gateway) => queryClient.setQueryData(gatewayQuery.queryKey, saved);
	const [provider, setProvider] = useState<GatewayName>(data.provider || "zarinpal");
	const [code, setCode] = useState("");
	const [isChanging, setChanging] = useState(false);
	const [isRemoving, setRemoving] = useState(false);
	const save = useMutation({ mutationFn: connectGateway, onSuccess: (saved) => { put(saved); setCode(""); setChanging(false); } });
	const turn = useMutation({ mutationFn: switchGateway, onSuccess: put });
	const remove = useMutation({ mutationFn: disconnectGateway, onSuccess: put, onSettled: () => setRemoving(false) });
	const error = save.error ?? turn.error ?? remove.error;
	const isConnected = data.code_end !== "";
	return (
		<SectionCard title={g.connection} actions={<StatusChip size="sm" tone={data.on ? "success" : "neutral"} label={data.on ? g.on : g.off} />}>
			<div className="flex flex-col gap-4">
				{error ? <Notice tone="danger" role="alert">{error.message}</Notice> : null}
				{data.has_address ? null : <Notice tone="warning">{g.noAddress}</Notice>}
				{isConnected && !isChanging ? (
					<>
						<p>{g.names[data.provider as GatewayName]} · <LtrText>{`…${data.code_end}`}</LtrText></p>
						<SwitchField label={g.turnOn} description={g.turnOnHint} value={turn.isPending ? turn.variables : data.on} onChange={(on) => turn.mutate(on)} />
						<div className="flex flex-wrap gap-2">
							<Button size="sm" variant="secondary" onPress={() => setChanging(true)}>{g.change}</Button>
							<Button size="sm" variant="danger-soft" onPress={() => setRemoving(true)}>{g.remove}</Button>
						</div>
					</>
				) : (
					<>
						<SelectField label={g.provider} value={provider} onChange={(value) => setProvider(value as GatewayName)} options={(["zarinpal", "zibal"] as const).map((value) => ({ value, label: g.names[value] }))} />
						<ol className="flex list-decimal flex-col gap-2 ps-5 text-sm text-muted">{g.steps[provider].map((step) => <li key={step}>{step}</li>)}</ol>
						<TextField label={g.code} value={code} onChange={setCode} type="password" dir="ltr" autoComplete="off" maxLength={100} />
						<div className="flex flex-wrap gap-2">
							<Button isDisabled={code.trim().length < 10} isPending={save.isPending} onPress={() => save.mutate({ provider, code: code.trim() })}>{g.connect}</Button>
							{isChanging ? <Button variant="secondary" onPress={() => { setChanging(false); setCode(""); }}>{t.common.cancel}</Button> : null}
						</div>
					</>
				)}
			</div>
			<ConfirmDialog isOpen={isRemoving} onOpenChange={setRemoving} tone="danger" title={g.removeTitle} description={g.removeBody} confirmLabel={g.remove} isPending={remove.isPending} onConfirm={() => remove.mutate()} />
		</SectionCard>
	);
}

function Recent() {
	const queryClient = useQueryClient();
	const { data, isError, refetch } = useQuery(onlinePaymentsQuery);
	const ask = useMutation({ mutationFn: askGateway, onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin"] }) });
	return (
		<SectionCard title={g.recent} description={g.recentHint}>
			{ask.isError ? <Notice tone="danger" role="alert">{ask.error.message}</Notice> : null}
			{isError ? <ErrorState onRetry={() => void refetch()} /> : data?.length === 0 ? <EmptyState title={g.none} /> : (
				<ul className="flex flex-col gap-3">
					{data?.map((row) => <Row key={row.id} row={row} isAsking={ask.isPending && ask.variables === row.id} onAsk={() => ask.mutate(row.id)} />)}
				</ul>
			)}
		</SectionCard>
	);
}

function Row({ row, isAsking, onAsk }: { row: OnlineRow; isAsking: boolean; onAsk: () => void }) {
	return (
		<li className="flex flex-col gap-2 rounded-field border border-border p-3">
			<div className="flex items-start justify-between gap-3">
				<span className="flex min-w-0 flex-col">
					<Link to="/students/$id" params={{ id: String(row.person_id) }} className="font-medium text-accent">{row.name}</Link>
					<span className="text-sm text-muted">{row.title}</span>
					<span className="text-sm text-muted tabular-nums">{formatToman(row.amount)} · {row.date}</span>
					{row.reference ? <span className="text-sm text-muted">{fill(g.reference, { ref: `\u2066${row.reference}\u2069` })}</span> : null}
				</span>
				<StatusChip size="sm" tone={ONLINE_TONE[row.status]} label={row.status_label} />
			</div>
			{row.warning ? <Notice tone="warning">{row.warning}</Notice> : null}
			{row.status === "PAID" ? null : <Button size="sm" variant="secondary" className="self-start" isPending={isAsking} onPress={onAsk}>{g.ask}</Button>}
		</li>
	);
}
