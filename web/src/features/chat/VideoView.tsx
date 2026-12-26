import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Button, Modal, Notice, StatusChip, TextAreaField } from "@nyxon/nasim";
import { useState } from "react";
import { fill, t } from "@/strings";
import { fileOf, judge, type Message, type Side } from "./api";

const c = t.chat;
export const TONES = { WAITING: "warning", GOOD: "success", FIX: "info" } as const;

/** A video on its own; for the coach, with the verdict on the form under it. */
export function VideoView({ side, chat, message, title, onClose }: { side: Side; chat: number; message: Message; title?: string; onClose: () => void }) {
	const queryClient = useQueryClient();
	const [note, setNote] = useState("");
	const say = useMutation({
		mutationFn: (verdict: "GOOD" | "FIX") => judge(message.id, verdict, note),
		onSuccess: async () => {
			await Promise.all([["chats"], ["chat"], ["admin", "waiting"]].map((queryKey) => queryClient.invalidateQueries({ queryKey })));
			onClose();
		},
	});
	const asks = side === "coach" && message.verdict === "WAITING";
	const name = message.exercise ? fill(c.formOf, { exercise: message.exercise }) : c.video;
	return (
		<Modal
			isOpen
			isBusy={say.isPending}
			onOpenChange={(open) => !open && onClose()}
			title={title ? `${title} · ${name}` : name}
			footer={asks ? (
				<>
					<Button variant="secondary" isPending={say.isPending && say.variables === "GOOD"} onPress={() => say.mutate("GOOD")}>{c.good}</Button>
					<Button isDisabled={!note.trim()} isPending={say.isPending && say.variables === "FIX"} onPress={() => say.mutate("FIX")}>{c.fix}</Button>
				</>
			) : undefined}
		>
			<div className="flex flex-col gap-4">
				{say.isError ? <Notice tone="danger" role="alert">{say.error.message}</Notice> : null}
				{/* biome-ignore lint/a11y/useMediaCaption: a phone's video of a movement has no captions */}
				<video src={fileOf(side, chat, message.id)} controls playsInline className="max-h-[50dvh] w-full rounded-field bg-surface-secondary" />
				{message.verdict ? <StatusChip tone={TONES[message.verdict]} label={c.verdicts[message.verdict]} /> : null}
				{message.text ? <p className="whitespace-pre-line text-sm">{message.text}</p> : null}
				{asks ? <TextAreaField label={c.verdictNote} description={c.verdictNoteHint} value={note} onChange={setNote} rows={3} maxLength={2000} /> : null}
			</div>
		</Modal>
	);
}
