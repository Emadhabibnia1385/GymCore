import { useMutation } from "@tanstack/react-query";
import { Button, Notice, RadioGroupField, TextAreaField } from "@nyxon/nasim";
import { useState } from "react";
import type { ExitBody, Option, Saved } from "./api";

type Words = { reason: string; note: string; send: string; close: string };

/** One reason and a few words. What the server answers stays until it is read. */
export function ReasonForm({ courseId, options, words, send, onSent, onClose }: { courseId: number; options: Option[]; words: Words; send: (body: ExitBody) => Promise<Saved>; onSent: () => void; onClose: () => void }) {
	const [reason, setReason] = useState<string | null>(null);
	const [note, setNote] = useState("");
	const save = useMutation({ mutationFn: () => send({ course_id: courseId, reason: reason ?? "", note: note.trim() || null }) });
	if (save.isSuccess) {
		return (
			<div className="flex flex-col gap-4">
				<Notice tone="success" role="status">{save.data.message}</Notice>
				<Button size="lg" onPress={() => { onSent(); onClose(); }}>{words.close}</Button>
			</div>
		);
	}
	return (
		<div className="flex flex-col gap-4">
			{save.isError ? <Notice tone="danger" role="alert">{save.error.message}</Notice> : null}
			<RadioGroupField label={words.reason} options={options} value={reason ?? ""} onChange={setReason} />
			<TextAreaField label={words.note} rows={3} maxLength={500} value={note} onChange={setNote} />
			<Button size="lg" isDisabled={!reason} isPending={save.isPending} onPress={() => save.mutate()}>{words.send}</Button>
		</div>
	);
}
