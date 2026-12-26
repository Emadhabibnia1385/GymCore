import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button, Modal, Notice, SelectField, TextAreaField, TextField } from "@nyxon/nasim";
import { useState } from "react";
import { addTemplateDay, saveTemplate, templatesQuery } from "@/features/selling/api";
import { fill, t } from "@/strings";

const m = t.templates;
const NEW = "new";

/** Keep a built program as a template, or as the next day of one. */
export function TemplateDialog({ row, onClose }: { row: { id: string; title: string }; onClose: () => void }) {
	const queryClient = useQueryClient();
	const templates = useQuery(templatesQuery);
	const [target, setTarget] = useState(NEW);
	const [title, setTitle] = useState(row.title);
	const [note, setNote] = useState("");
	const save = useMutation({
		mutationFn: () => (target === NEW ? saveTemplate({ workout_id: Number(row.id), title, note }) : addTemplateDay(Number(target), Number(row.id))),
		onSuccess: async () => { await queryClient.invalidateQueries({ queryKey: templatesQuery.queryKey }); onClose(); },
	});
	return (
		<Modal isOpen onOpenChange={(isOpen) => !isOpen && onClose()} title={fill(m.saveTitle, { name: row.title })} description={m.saveHint} isBusy={save.isPending} footer={<Button isDisabled={target === NEW && !title.trim()} isPending={save.isPending} onPress={() => save.mutate()}>{t.common.save}</Button>}>
			<div className="flex flex-col gap-4">
				{save.isError ? <Notice tone="danger" role="alert">{save.error.message}</Notice> : null}
				{templates.data?.length ? <SelectField label={m.target} value={target} onChange={(value) => setTarget(value ?? NEW)} options={[{ value: NEW, label: m.newOne }, ...templates.data.map((one) => ({ value: String(one.id), label: fill(m.nextDayOf, { name: one.title }) }))]} /> : null}
				{target === NEW ? (
					<>
						<TextField label={m.title} value={title} onChange={setTitle} maxLength={150} isRequired />
						<TextAreaField label={m.note} value={note} onChange={setNote} rows={2} maxLength={1000} />
					</>
				) : null}
			</div>
		</Modal>
	);
}
