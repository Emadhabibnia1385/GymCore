import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Button, ConfirmDialog, CopyField, ErrorState, Notice, PageHeader, PageSkeleton, SectionCard, StatusChip } from "@nyxon/nasim";
import { useState } from "react";
import { download } from "@/shared/download";
import { fill, t } from "@/strings";
import { connectionQuery, makeKey, PLUGIN_URL, removeKey } from "./connection";

const w = t.website;

/** Connecting the coach's own website: the plugin, the key and whether forms arrive. */
export function WebsitePage() {
	const queryClient = useQueryClient();
	const query = useQuery(connectionQuery);
	const [asking, setAsking] = useState<"renew" | "remove" | null>(null);
	const settle = async () => { setAsking(null); await queryClient.invalidateQueries({ queryKey: connectionQuery.queryKey }); };
	const make = useMutation({ mutationFn: makeKey, gcTime: 0, onSuccess: settle });
	const remove = useMutation({ mutationFn: removeKey, onSuccess: async () => { make.reset(); await settle(); } });
	if (query.isPending) return <PageSkeleton />;
	if (query.isError) return <ErrorState as="h1" onRetry={() => void query.refetch()} />;
	const { panel_url, ready, fixed, last_form } = query.data;
	const failed = make.isError || remove.isError;
	return (
		<div className="flex flex-col gap-4">
			<PageHeader title={w.title} description={w.hint} />
			<SectionCard title={w.status} actions={<Link to="/registrations" className="text-sm text-accent underline">{w.seeForms}</Link>}>
				<div className="flex flex-wrap items-center gap-3">
					<StatusChip tone={!ready ? "neutral" : last_form ? "success" : "warning"} label={!ready ? w.off : last_form ? w.on : w.waiting} />
					{last_form ? <span className="text-sm text-muted">{fill(w.lastForm, { date: last_form })}</span> : null}
				</div>
			</SectionCard>
			<SectionCard title={w.plugin} description={w.pluginHint}>
				<Button onPress={() => download(PLUGIN_URL)}>{w.download}</Button>
			</SectionCard>
			<SectionCard title={w.key} description={w.keyHint}>
				<div className="flex flex-col gap-4">
					{failed ? <Notice tone="danger" role="alert">{t.errors.generic}</Notice> : null}
					{panel_url ? null : <Notice tone="warning">{w.noUrl}</Notice>}
					<CopyField label={w.panelUrl} value={panel_url || window.location.origin} />
					{make.data ? <><CopyField label={w.newKey} value={make.data.key} /><Notice tone="warning" role="status">{w.once}</Notice></> : null}
					{fixed ? <p className="text-sm text-muted">{w.fixed}</p> : null}
					<div className="flex flex-wrap gap-2">
						<Button isPending={make.isPending} onPress={() => (ready && !fixed ? setAsking("renew") : make.mutate())}>{ready && !fixed ? w.renew : w.make}</Button>
						{ready && !fixed ? <Button variant="danger-soft" onPress={() => setAsking("remove")}>{w.remove}</Button> : null}
					</div>
				</div>
			</SectionCard>
			<SectionCard title={w.map} description={w.mapHint} />
			<SectionCard title={w.other} description={w.otherHint} />
			<ConfirmDialog isOpen={asking === "renew"} onOpenChange={(isOpen) => !isOpen && setAsking(null)} title={w.renewTitle} description={w.renewBody} confirmLabel={w.renew} isPending={make.isPending} onConfirm={() => make.mutate()} />
			<ConfirmDialog isOpen={asking === "remove"} onOpenChange={(isOpen) => !isOpen && setAsking(null)} tone="danger" title={w.removeTitle} description={w.removeBody} confirmLabel={w.remove} isPending={remove.isPending} onConfirm={() => remove.mutate()} />
		</div>
	);
}
