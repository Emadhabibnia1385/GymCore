import { useMutation, useQueryClient } from "@tanstack/react-query";
import { FormDialog, Notice, OptionCards, SelectField, TextField } from "@nyxon/nasim";
import { useState } from "react";
import { StudentPicker, type Picked } from "@/features/workouts";
import { t } from "@/strings";
import { createKey, keysQuery } from "./api";

const f = t.connections.form;
const DAYS = ["30", "90", "365", "0"] as const;

/** A new key: what it is for, what it may do, for how long, and as whom. */
export function KeyDialog({ isOpen, onClose, onMade }: { isOpen: boolean; onClose: () => void; onMade: (key: string) => void }) {
	const queryClient = useQueryClient();
	const [name, setName] = useState("");
	const [access, setAccess] = useState("write");
	const [days, setDays] = useState<string>("365");
	const [who, setWho] = useState("me");
	const [student, setStudent] = useState<Picked | null>(null);
	const [problem, setProblem] = useState<string | null>(null);
	const make = useMutation({ mutationFn: createKey, gcTime: 0 });
	const submit = async () => {
		const missing = !name.trim() ? f.needName : who === "student" && !student ? f.needStudent : null;
		setProblem(missing);
		if (missing) return false;
		const made = await make.mutateAsync({ name: name.trim(), can_write: access === "write", days: Number(days) || null, person_id: who === "student" ? student!.id : null });
		await queryClient.invalidateQueries({ queryKey: keysQuery.queryKey });
		onMade(made.key);
		return true;
	};
	const error = problem ?? make.error?.message;
	return (
		<FormDialog isOpen={isOpen} onOpenChange={(open) => !open && onClose()} title={f.title} submitLabel={f.submit} isDirty={name !== ""} onSubmit={submit}>
			<div className="flex flex-col gap-5">
				{error ? <Notice tone="danger" role="alert">{error}</Notice> : null}
				<TextField label={f.name} description={f.nameHint} placeholder={f.namePlaceholder} value={name} onChange={setName} maxLength={60} />
				<OptionCards label={f.access} value={access} onChange={setAccess} options={[{ value: "write", title: f.write, description: f.writeHint }, { value: "read", title: f.read, description: f.readHint }]} />
				<OptionCards label={f.who} value={who} onChange={setWho} options={[{ value: "me", title: f.me, description: f.meHint }, { value: "student", title: f.student, description: f.studentHint }]} />
				{who === "student" ? <StudentPicker value={student} onChange={setStudent} /> : null}
				<SelectField label={f.days} value={days} onChange={(value) => setDays(value ?? "365")} options={DAYS.map((value) => ({ value, label: f.dayOptions[value] }))} />
			</div>
		</FormDialog>
	);
}
