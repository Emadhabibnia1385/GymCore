import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button, ConfirmDialog, Modal, Notice, SelectField, SwitchField, TextAreaField, TextField } from "@nyxon/nasim";
import { useState } from "react";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import { audiencesQuery, codesQuery, recipientsQuery, sendCampaign } from "./api";

const g = t.growth;
const NONE = "none";

export type Draft = { title: string; audience: string; text: string; wantsCode: boolean };

/** One message to a group: who gets it is on the screen before anything is sent. */
export function CampaignDialog({ draft, onClose, onSent }: { draft: Draft; onClose: () => void; onSent: (message: string) => void }) {
	const queryClient = useQueryClient();
	const [title, setTitle] = useState(draft.title);
	const [audience, setAudience] = useState(draft.audience);
	const [text, setText] = useState(draft.text);
	const [code, setCode] = useState(NONE);
	const [all, setAll] = useState(false);
	const [asking, setAsking] = useState(false);
	const audiences = useQuery(audiencesQuery);
	const codes = useQuery(codesQuery);
	const people = useQuery(recipientsQuery(audience, all));
	const send = useMutation({
		mutationFn: () => sendCampaign({ title, audience, text, code_id: code === NONE ? null : Number(code), include_recent: all }),
		onSuccess: async ({ message }) => {
			await queryClient.invalidateQueries({ queryKey: ["admin", "growth"] });
			onSent(message);
		},
		onError: () => setAsking(false),
	});
	const usable = (codes.data ?? []).filter((row) => row.active && !row.expired);
	const rows = people.data ?? [];
	const count = (status: string) => rows.filter((row) => row.status === status).length;
	const unreachable = rows.filter((row) => row.status === "no_bot");
	const ready = title.trim() && text.trim() && count("send") > 0;
	return (
		<Modal isOpen size="lg" isDismissable={false} isBusy={send.isPending} onOpenChange={(open) => !open && onClose()} title={g.newCampaign} footer={<Button isDisabled={!ready} onPress={() => setAsking(true)}>{g.send}</Button>}>
			<div className="flex flex-col gap-4">
				{send.isError ? <Notice tone="danger" role="alert">{send.error.message}</Notice> : null}
				<SelectField label={g.audience} value={audience} onChange={(value) => setAudience(String(value ?? "all"))} options={(audiences.data ?? []).map((row) => ({ value: row.key, label: fill(g.audienceOption, { label: row.label, n: formatNumber(row.count) }) }))} />
				<TextAreaField label={g.text} description={g.textHint} value={text} onChange={setText} rows={6} maxLength={3500} />
				<SelectField label={g.code} value={code} onChange={(value) => setCode(String(value ?? NONE))} options={[{ value: NONE, label: g.noCode }, ...usable.map((row) => ({ value: String(row.id), label: row.code }))]} />
				{draft.wantsCode && code === NONE ? <Notice tone="info">{g.wantsCode}</Notice> : null}
				<TextField label={g.name} value={title} onChange={setTitle} maxLength={150} />
				<SwitchField label={g.recent} value={all} onChange={setAll} />
				<div className="flex flex-col gap-2 rounded-field border border-border p-4 text-sm" aria-live="polite">
					<span className="font-medium">{fill(g.willGet, { n: formatNumber(count("send")) })}</span>
					{count("recent") ? <span className="text-muted">{fill(g.willRest, { n: formatNumber(count("recent")) })}</span> : null}
					{count("stopped") ? <span className="text-muted">{fill(g.stopped, { n: formatNumber(count("stopped")) })}</span> : null}
					{unreachable.length ? (
						<>
							<span className="text-muted">{fill(g.noBot, { n: formatNumber(unreachable.length) })}</span>
							<ul className="flex flex-wrap gap-x-4 gap-y-1">
								{unreachable.map((row) => <li key={row.person_id}>{row.phone ? <a href={`tel:${row.phone}`} className="text-accent underline">{row.name}</a> : row.name}</li>)}
							</ul>
						</>
					) : null}
				</div>
			</div>
			<ConfirmDialog isOpen={asking} onOpenChange={setAsking} title={fill(g.confirm, { n: formatNumber(count("send")) })} description={g.confirmBody} confirmLabel={g.send} isPending={send.isPending} onConfirm={() => send.mutate()} />
		</Modal>
	);
}
