import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Button, Modal, Notice, TextField } from "@nyxon/nasim";
import { useState } from "react";
import { fill, t } from "@/strings";
import { copyWorkout, createWorkout, type WorkoutRow } from "./api";
import { type Picked, StudentPicker } from "./StudentPicker";

const w = t.workouts;

export function CreateDialog({ person, onClose, onMade }: { person: Picked | null; onClose: () => void; onMade: (id: string) => void }) {
	const queryClient = useQueryClient();
	const [student, setStudent] = useState(person);
	const [title, setTitle] = useState<string>(w.defaultTitle);
	const make = useMutation({
		mutationFn: () => createWorkout({ person_id: student!.id, title: title.trim() }),
		onSuccess: async (made) => {
			await queryClient.invalidateQueries({ queryKey: ["admin", "workouts"] });
			onMade(String(made.id));
		},
	});
	return (
		<Modal isOpen onOpenChange={(isOpen) => !isOpen && onClose()} title={w.create} description={w.createHint} isBusy={make.isPending} footer={<Button isDisabled={!student || !title.trim()} isPending={make.isPending} onPress={() => make.mutate()}>{w.createGo}</Button>}>
			<div className="flex min-h-64 flex-col gap-4">
				{make.isError ? <Notice tone="danger" role="alert">{make.error.message}</Notice> : null}
				<StudentPicker value={student} onChange={setStudent} />
				<TextField label={w.titleField} value={title} onChange={setTitle} maxLength={150} isRequired />
			</div>
		</Modal>
	);
}

export function CopyDialog({ row, onClose, onMade }: { row: Pick<WorkoutRow, "title"> & { id: string }; onClose: () => void; onMade: (id: string) => void }) {
	const queryClient = useQueryClient();
	const [student, setStudent] = useState<Picked | null>(null);
	const copy = useMutation({
		mutationFn: () => copyWorkout(Number(row.id), student!.id),
		onSuccess: async (made) => {
			await queryClient.invalidateQueries({ queryKey: ["admin", "workouts"] });
			onMade(String(made.id));
		},
	});
	return (
		<Modal isOpen onOpenChange={(isOpen) => !isOpen && onClose()} title={fill(w.copyTitle, { title: row.title })} description={w.copyHint} isBusy={copy.isPending} footer={<Button isDisabled={!student} isPending={copy.isPending} onPress={() => copy.mutate()}>{w.copyGo}</Button>}>
			<div className="flex min-h-64 flex-col gap-4">
				{copy.isError ? <Notice tone="danger" role="alert">{copy.error.message}</Notice> : null}
				<StudentPicker value={student} onChange={setStudent} />
			</div>
		</Modal>
	);
}
