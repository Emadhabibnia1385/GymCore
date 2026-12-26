import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button, ConfirmDialog, CopyButton, CopyField, type DataColumn, DataTable, Notice, PageHeader, RowActions, SectionCard, StatusChip, Tabs } from "@nyxon/nasim";
import { useState } from "react";
import { download } from "@/shared/download";
import { fill, t } from "@/strings";
import { deleteKey, GUIDE_PATH, type Key, keysQuery, OPENAPI_PATH } from "./api";
import { KeyDialog } from "./KeyDialog";
import { PLACEHOLDER, snippet, TOOLS, type Tool } from "./snippets";

const c = t.connections;
const HINTS: Record<Tool, string> = { prompt: c.promptHint, claude: c.claudeHint, codex: c.codexHint, other: c.otherHint, rest: c.restHint };

/** Keys for agents and programs, and the ready text that connects each of them. */
export function ConnectionsPage() {
	const [isAdding, setAdding] = useState(false);
	const [secret, setSecret] = useState<string | null>(null);
	const url = window.location.origin;
	return (
		<div className="flex flex-col gap-4">
			<PageHeader title={c.title} description={c.hint} />
			<SectionCard title={c.keys} description={c.keysHint} actions={<Button size="sm" onPress={() => setAdding(true)}>{c.add}</Button>}>
				<div className="flex flex-col gap-4">
					{secret ? <><CopyField label={c.newKey} value={secret} /><Notice tone="warning" role="status">{c.once}</Notice></> : null}
					<KeyTable onGone={(gone) => setSecret((shown) => (shown?.endsWith(gone.hint) ? null : shown))} />
				</div>
			</SectionCard>
			<SectionCard title={c.connect} description={c.connectHint}>
				<div className="flex flex-col gap-4">
					{secret ? null : <Notice tone="info">{fill(c.noKeyYet, { key: PLACEHOLDER })}</Notice>}
					<Tabs
						label={c.connect}
						items={TOOLS.map((tool) => ({
							id: tool, label: c.tools[tool],
							content: (
								<div className="flex flex-col gap-3">
									<p className="text-sm text-muted">{HINTS[tool]}</p>
									{tool === "prompt" ? <PromptText value={snippet(tool, url, secret ?? PLACEHOLDER)} /> : <CopyField multiline label={c.snippet} value={snippet(tool, url, secret ?? PLACEHOLDER)} />}
								</div>
							),
						}))}
					/>
					<p className="text-sm text-muted">{c.webApps}</p>
				</div>
			</SectionCard>
			<div className="grid grid-cols-1 items-start gap-4 xl:grid-cols-2">
				<SectionCard title={c.ask} description={c.askHint}>
					<ul className="flex flex-col gap-2">
						{c.examples.map((example) => <li key={example} className="rounded-field border border-border bg-surface-secondary p-3 text-sm">{example}</li>)}
					</ul>
				</SectionCard>
				<SectionCard title={c.docs} description={c.docsHint}>
					<div className="flex flex-col gap-4">
						<CopyField label={c.mcpUrl} value={`${url}/api/mcp`} />
						<CopyField label={c.openapiUrl} value={url + OPENAPI_PATH} />
						<div className="flex flex-wrap gap-2">
							<Button variant="secondary" onPress={() => download(OPENAPI_PATH)}>{c.openapi}</Button>
							<Button variant="secondary" onPress={() => download(GUIDE_PATH)}>{c.guide}</Button>
						</div>
					</div>
				</SectionCard>
			</div>
			{isAdding ? <KeyDialog isOpen onClose={() => setAdding(false)} onMade={setSecret} /> : null}
		</div>
	);
}

/** Persian words around addresses and commands: every line runs in its own direction, which a code field cannot do. */
function PromptText({ value }: { value: string }) {
	return (
		<div className="flex flex-col items-start gap-3">
			<CopyButton value={value} label={c.copyPrompt} />
			<div className="max-h-80 w-full overflow-y-auto rounded-field border border-border bg-surface-secondary p-4 text-sm leading-7" tabIndex={0} role="region" aria-label={c.tools.prompt}>
				{value.split("\n").map((line, index) => <p key={index} dir="auto" className={`min-h-4 whitespace-pre-wrap break-words${/^[a-z]/i.test(line) ? " font-mono" : ""}`}>{line}</p>)}
			</div>
		</div>
	);
}

function KeyTable({ onGone }: { onGone: (key: Key) => void }) {
	const queryClient = useQueryClient();
	const query = useQuery(keysQuery);
	const [leaving, setLeaving] = useState<Key | null>(null);
	const remove = useMutation({
		mutationFn: (key: Key) => deleteKey(key.id),
		onSuccess: async (_, key) => { setLeaving(null); onGone(key); await queryClient.invalidateQueries({ queryKey: keysQuery.queryKey }); },
	});
	const columns: DataColumn<Key>[] = [
		{ id: "name", header: c.name, isRowHeader: true, cell: (key) => <span className="flex flex-col"><span className="font-medium">{key.name}</span><span dir="ltr" className="font-mono text-xs text-muted">{`gck_…${key.hint}`}</span></span> },
		{ id: "access", header: c.access, cell: (key) => <StatusChip size="sm" tone={key.can_write ? "warning" : "info"} label={key.can_write ? c.write : c.read} /> },
		{ id: "acts", header: c.acts, cell: (key) => (key.coach ? fill(c.coach, { name: key.person }) : key.person) },
		{ id: "used", header: c.lastUsed, cell: (key) => key.last_used ?? c.never },
		{ id: "expires", header: c.expires, cell: (key) => (key.expired ? <StatusChip size="sm" tone="danger" label={c.expired} /> : (key.expires ?? c.forever)) },
		{ id: "actions", header: "", isActions: true, cell: (key) => <RowActions label={fill(c.actionsOf, { name: key.name })} items={[{ id: "remove", label: c.remove, tone: "danger" }]} onAction={() => setLeaving(key)} /> },
	];
	return (
		<>
			{remove.isError ? <Notice tone="danger" role="alert">{remove.error.message}</Notice> : null}
			<DataTable
				ariaLabel={c.keys} columns={columns} rows={query.data} getRowId={(key) => String(key.id)} cards="sm"
				status={query.isPending ? "loading" : query.isError ? "error" : "ready"} onRetry={() => void query.refetch()}
				emptyTitle={c.none} empty={c.noneHint}
			/>
			<ConfirmDialog
				isOpen={leaving !== null} onOpenChange={(open) => !open && setLeaving(null)} tone="danger" title={leaving ? fill(c.removeTitle, { name: leaving.name }) : ""}
				description={c.removeBody} confirmLabel={c.remove} isPending={remove.isPending} onConfirm={() => { if (leaving) remove.mutate(leaving); }}
			/>
		</>
	);
}
