import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Button, EmptyState, ErrorState, Notice, PageHeader, PageSkeleton, SectionCard, StatusChip } from "@nyxon/nasim";
import { formatToman } from "@/shared/format";
import { fill, t } from "@/strings";
import { askGateway, connectGateway, disconnectGateway, type Gateway, gatewayQuery, type OnlineRow, onlinePaymentsQuery, switchGateway } from "./api";
import { GatewayConnection } from "./GatewayConnection";
import { ONLINE_TONE } from "./tone";

const g = t.gateway;
const CALLS = { connect: connectGateway, turn: switchGateway, disconnect: disconnectGateway };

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
	return <GatewayConnection data={data} calls={CALLS} onSaved={(saved) => queryClient.setQueryData(gatewayQuery.queryKey, saved)} turnOn={g.turnOn} turnOnHint={g.turnOnHint} removeBody={g.removeBody} />;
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
