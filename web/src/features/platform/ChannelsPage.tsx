import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button, ConfirmDialog, CopyField, ErrorState, LtrText, Notice, PageHeader, PageSkeleton, SectionCard, StatusChip, TextField } from "@nyxon/nasim";
import { useState } from "react";
import { TelegramLinkCard } from "@/features/auth";
import { fill, t } from "@/strings";
import { type Bot, type BotPlatform, type Channels, channelsQuery, checkDomain, removeBot, removeDomain, setBot, setDomain } from "./api";

const c = t.channels;
const OPEN: Record<BotPlatform, string> = { TELEGRAM: "https://t.me/", BALE: "https://ble.ir/" };

/** The coach's own Telegram and Bale bots, and the address their panel opens at. */
export function ChannelsPage() {
	const { data, isPending, isError, refetch } = useQuery(channelsQuery);
	if (isPending) return <PageSkeleton />;
	if (isError) return <ErrorState as="h1" onRetry={() => void refetch()} />;
	const bot = (platform: BotPlatform) => data.bots.find((row) => row.platform === platform);
	return (
		<div className="flex flex-col gap-4">
			<PageHeader title={c.title} description={c.hint} />
			<div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-2">
				<BotCard platform="TELEGRAM" title={c.telegram} steps={c.telegramSteps} bot={bot("TELEGRAM")} />
				<BotCard platform="BALE" title={c.bale} steps={c.baleSteps} bot={bot("BALE")} />
				{bot("TELEGRAM") && !data.telegram_linked ? (
					<div className="flex flex-col gap-3 lg:col-span-2">
						<Notice tone="warning">{c.notLinked}</Notice>
						<TelegramLinkCard />
					</div>
				) : null}
				<SectionCard title={c.host} description={c.hostHint}><CopyField label={c.host} value={`https://${data.own_host}`} /></SectionCard>
				<DomainCard data={data} />
			</div>
		</div>
	);
}

function useRefresh() {
	const queryClient = useQueryClient();
	return () => queryClient.invalidateQueries({ queryKey: ["admin"] });
}

function BotCard({ platform, title, steps, bot }: { platform: BotPlatform; title: string; steps: readonly string[]; bot: Bot | undefined }) {
	const refresh = useRefresh();
	const [token, setToken] = useState("");
	const [isChanging, setChanging] = useState(false);
	const [isRemoving, setRemoving] = useState(false);
	const save = useMutation({ mutationFn: () => setBot(platform, token.trim()), onSuccess: async () => { setToken(""); setChanging(false); await refresh(); } });
	const remove = useMutation({ mutationFn: () => removeBot(platform), onSuccess: async () => { save.reset(); await refresh(); }, onSettled: () => setRemoving(false) });
	const error = save.error ?? remove.error;
	return (
		<SectionCard title={title} actions={<StatusChip size="sm" tone={bot ? "success" : "neutral"} label={bot ? c.on : c.off} />}>
			<div className="flex flex-col gap-4">
				{error ? <Notice tone="danger" role="alert">{error.message}</Notice> : null}
				{save.data && bot ? <Notice tone="success" role="status">{fill(c.started, { name: `\u2066${save.data.username}\u2069` })}</Notice> : null}
				{bot ? <LtrText className="self-start font-medium">{`@${bot.username}`}</LtrText> : null}
				{bot && !isChanging ? (
					<div className="flex flex-wrap gap-2">
						<Button size="sm" onPress={() => window.open(OPEN[platform] + bot.username, "_blank", "noopener")}>{c.openBot}</Button>
						<Button size="sm" variant="secondary" onPress={() => setChanging(true)}>{c.change}</Button>
						<Button size="sm" variant="danger-soft" onPress={() => setRemoving(true)}>{c.remove}</Button>
					</div>
				) : (
					<>
						<ol className="flex list-decimal flex-col gap-2 ps-5 text-sm text-muted">{steps.map((step) => <li key={step}>{step}</li>)}</ol>
						<TextField label={c.token} description={c.tokenHint} value={token} onChange={setToken} type="password" dir="ltr" autoComplete="off" maxLength={200} />
						<div className="flex flex-wrap gap-2">
							<Button isDisabled={token.trim().length < 20} isPending={save.isPending} onPress={() => save.mutate()}>{c.connect}</Button>
							{isChanging ? <Button variant="secondary" onPress={() => { setChanging(false); setToken(""); }}>{t.common.cancel}</Button> : null}
						</div>
					</>
				)}
			</div>
			<ConfirmDialog isOpen={isRemoving} onOpenChange={setRemoving} tone="danger" title={fill(c.removeTitle, { name: `\u2066@${bot?.username ?? ""}\u2069` })} description={c.removeBody} confirmLabel={c.remove} isPending={remove.isPending} onConfirm={() => remove.mutate()} />
		</SectionCard>
	);
}

function DomainCard({ data }: { data: Channels }) {
	const refresh = useRefresh();
	const { domain } = data;
	const [host, setHost] = useState("");
	const [isRemoving, setRemoving] = useState(false);
	const save = useMutation({ mutationFn: () => setDomain(host.trim()), onSuccess: async () => { setHost(""); await refresh(); } });
	const check = useMutation({ mutationFn: checkDomain, onSuccess: refresh });
	const remove = useMutation({ mutationFn: removeDomain, onSuccess: async () => { check.reset(); await refresh(); }, onSettled: () => setRemoving(false) });
	const error = save.error ?? check.error ?? remove.error;
	return (
		<SectionCard title={c.domain} description={c.domainHint} actions={domain ? <StatusChip size="sm" tone={domain.verified ? "success" : "warning"} label={domain.verified ? c.on : c.off} /> : undefined}>
			<div className="flex flex-col gap-4">
				{error ? <Notice tone="danger" role="alert">{error.message}</Notice> : null}
				{domain ? (
					<>
						<LtrText className="self-start font-medium">{domain.host}</LtrText>
						<Notice tone={domain.verified ? "success" : "info"} role="status">{domain.verified ? c.domainOn : c.domainWait}</Notice>
						{domain.verified ? null : <CopyField label={c.record} value={data.point_to} />}
						{check.data && !check.data.verified ? <Notice tone="warning" role="status">{c.notYet}</Notice> : null}
						<div className="flex flex-wrap gap-2">
							{domain.verified ? null : <Button size="sm" isPending={check.isPending} onPress={() => check.mutate()}>{c.check}</Button>}
							<Button size="sm" variant="danger-soft" onPress={() => setRemoving(true)}>{c.removeDomain}</Button>
						</div>
					</>
				) : (
					<>
						<TextField label={c.domainField} description={c.domainExample} value={host} onChange={setHost} dir="ltr" inputMode="url" autoComplete="off" maxLength={200} />
						<Button className="self-start" isDisabled={!host.includes(".")} isPending={save.isPending} onPress={() => save.mutate()}>{c.saveDomain}</Button>
					</>
				)}
			</div>
			<ConfirmDialog isOpen={isRemoving} onOpenChange={setRemoving} tone="danger" title={c.removeDomain} description={c.removeDomainBody} confirmLabel={c.removeDomain} isPending={remove.isPending} onConfirm={() => remove.mutate()} />
		</SectionCard>
	);
}
