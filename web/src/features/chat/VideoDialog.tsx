import { useMutation } from "@tanstack/react-query";
import { Button, Modal, Notice, TextAreaField, TextField } from "@nyxon/nasim";
import { useEffect, useMemo, useRef, useState } from "react";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import { sayFile, type Side, type Thread } from "./api";

const c = t.chat;
const MB = 1024 * 1024;
const MOST = 20;

/** An athlete's video of one exercise for the coach to judge; from the coach, a plain video. */
export function VideoDialog({ side, id, exercise, onClose, onSent }: { side: Side; id: number; exercise: string; onClose: () => void; onSent: (thread: Thread) => void }) {
	const [name, setName] = useState(exercise);
	const [note, setNote] = useState("");
	const [file, setFile] = useState<File | null>(null);
	const picker = useRef<HTMLInputElement>(null);
	const isStudent = side === "student";
	const url = useMemo(() => (file ? URL.createObjectURL(file) : null), [file]);
	useEffect(() => () => { if (url) URL.revokeObjectURL(url); }, [url]);
	const size = file ? file.size / MB : 0;
	const send = useMutation({
		mutationFn: (video: File) => sayFile(side, id, video, { kind: "video", text: note.trim(), exercise: isStudent ? name.trim() : "" }),
		onSuccess: onSent,
	});
	return (
		<Modal
			isOpen
			isDismissable={false}
			isBusy={send.isPending}
			onOpenChange={(open) => !open && onClose()}
			title={isStudent ? c.formTitle : c.video}
			description={isStudent ? c.formHint : undefined}
			footer={<Button isPending={send.isPending} isDisabled={!file || size > MOST || (isStudent && !name.trim())} onPress={() => file && send.mutate(file)}>{c.send}</Button>}
		>
			<div className="flex flex-col gap-4">
				{send.isError ? <Notice tone="danger" role="alert">{send.error.message}</Notice> : null}
				{isStudent ? <TextField label={c.exercise} value={name} onChange={setName} maxLength={150} isRequired /> : null}
				<div className="flex flex-wrap items-center gap-3">
					<Button variant="secondary" onPress={() => picker.current?.click()}>{c.chooseVideo}</Button>
					<span className="min-w-0 truncate text-sm text-muted" dir="auto">{file?.name ?? c.noVideo}</span>
					<input ref={picker} type="file" accept="video/*" className="sr-only" tabIndex={-1} aria-hidden onChange={(event) => { const picked = event.target.files?.[0]; event.target.value = ""; if (picked) setFile(picked); }} />
				</div>
				{size > MOST ? <Notice tone="warning" role="alert">{fill(c.tooLarge, { n: formatNumber(Math.ceil(size)) })}</Notice> : null}
				{url ? <video src={url} controls playsInline muted className="max-h-64 w-full rounded-field bg-surface-secondary" /> : null}
				<TextAreaField label={c.formNote} value={note} onChange={setNote} rows={2} maxLength={1000} />
			</div>
		</Modal>
	);
}
