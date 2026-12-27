import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";
import { Button, CopyField, LtrText, Notice, NumberField, TextAreaField, TextField } from "@nyxon/nasim";
import { useState } from "react";
import { fill, t } from "@/strings";
import { addCoach, type CoachView, editCoach, PLATFORM } from "./api";

const p = t.platform;

/** A new coach, ending with the link to send them; or the details of one there is. */
export function CoachForm({ row, lead, domain, onClose }: { row?: CoachView; lead?: { id: number; name: string; phone: string | null }; domain: string; onClose: () => void }) {
	const queryClient = useQueryClient();
	const navigate = useNavigate();
	const [name, setName] = useState(row?.name ?? lead?.name ?? "");
	const [phone, setPhone] = useState(row?.phone ?? lead?.phone ?? "");
	const [slug, setSlug] = useState(row?.slug ?? "");
	const [note, setNote] = useState(row?.note ?? "");
	const [trial, setTrial] = useState<number | undefined>();
	const body = { name: name.trim(), slug: slug.trim(), phone: phone.trim() || null, note: note.trim() || null };
	const refresh = () => queryClient.invalidateQueries({ queryKey: PLATFORM });
	const add = useMutation({ mutationFn: () => addCoach({ ...body, trial_days: trial ?? null, lead_id: lead?.id ?? null }), gcTime: 0, onSuccess: refresh });
	const edit = useMutation({ mutationFn: () => editCoach(row?.id ?? 0, body), onSuccess: async () => { await refresh(); onClose(); } });
	const save = row ? edit : add;

	if (add.data) {
		const { id, invite } = add.data;
		return (
			<div className="flex flex-col gap-4">
				{invite ? (
					<>
						<Notice tone="success" role="status" title={fill(p.made, { name: body.name })}>{p.inviteHint}</Notice>
						<CopyField label={p.inviteLink} value={invite} />
					</>
				) : <Notice tone="danger" role="alert">{p.buildFailed}</Notice>}
				<Button variant="secondary" onPress={() => { onClose(); void navigate({ to: "/coaches/$id", params: { id: String(id) } }); }}>{p.open}</Button>
			</div>
		);
	}
	return (
		<div className="flex flex-col gap-4">
			{save.isError ? <Notice tone="danger" role="alert">{save.error.message}</Notice> : null}
			<TextField label={p.name} value={name} onChange={setName} maxLength={120} isRequired />
			<TextField label={p.slug} value={slug} onChange={(value) => setSlug(value.toLowerCase())} dir="ltr" maxLength={30} autoComplete="off" isRequired description={slug.trim() ? <>{p.address} <LtrText>{`${slug.trim()}.${domain}`}</LtrText></> : p.slugHint} />
			{row && slug.trim() !== row.slug ? <Notice tone="warning">{p.slugWarn}</Notice> : null}
			<TextField label={p.phone} value={phone} onChange={setPhone} type="tel" dir="ltr" maxLength={20} autoComplete="off" />
			{row ? null : <NumberField label={p.trialDays} value={trial} onChange={setTrial} minValue={1} maxValue={730} description={p.trialHint} reportWhileTyping hideSteppers />}
			<TextAreaField label={p.note} value={note} onChange={setNote} maxLength={2000} />
			<Button size="lg" isDisabled={!body.name || body.slug.length < 3} isPending={save.isPending} onPress={() => save.mutate()}>{row ? t.common.save : p.create}</Button>
			{add.isPending ? <p role="status" className="text-sm text-muted">{p.creating}</p> : null}
		</div>
	);
}
