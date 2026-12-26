import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button, ConfirmDialog, ErrorState, LoadingState, Modal, MultiSelect, Notice, SwitchField, TextField } from "@nyxon/nasim";
import { useState } from "react";
import { studentsQuery } from "@/features/students/api";
import { t } from "@/strings";
import { deleteGroup, type GroupBody, groupQuery, saveGroup } from "./api";

const c = t.chat;
type Props = { id: number | null; onClose: () => void; onSaved: (id: number) => void; onDeleted?: () => void };

export function GroupDialog(props: Props) {
	const { id, onClose } = props;
	const group = useQuery({ ...groupQuery(id ?? 0), enabled: id !== null });
	if (id === null) return <GroupForm {...props} start={{ title: "", member_ids: [], members_write: true, closed: false }} />;
	if (group.data) return <GroupForm {...props} start={group.data} />;
	return <Modal isOpen onOpenChange={(open) => !open && onClose()} title={c.editGroup}>{group.isError ? <ErrorState onRetry={() => void group.refetch()} /> : <LoadingState />}</Modal>;
}

function GroupForm({ id, start, onClose, onSaved, onDeleted }: Props & { start: GroupBody }) {
	const queryClient = useQueryClient();
	const [title, setTitle] = useState(start.title);
	const [members, setMembers] = useState(start.member_ids.map(String));
	const [writes, setWrites] = useState(start.members_write);
	const [closed, setClosed] = useState(start.closed);
	const [deleting, setDeleting] = useState(false);
	const students = useQuery(studentsQuery(null, "")).data?.rows ?? [];
	const refresh = () => Promise.all([["chats"], ["chat"]].map((queryKey) => queryClient.invalidateQueries({ queryKey })));
	const save = useMutation({
		mutationFn: () => saveGroup(id, { title: title.trim(), member_ids: members.map(Number), members_write: writes, closed }),
		onSuccess: async (saved) => { await refresh(); onSaved(saved); },
	});
	const remove = useMutation({
		mutationFn: () => deleteGroup(id ?? 0),
		onSuccess: async () => { onDeleted?.(); await queryClient.invalidateQueries({ queryKey: ["chats"] }); },
	});
	const error = save.error ?? remove.error;
	return (
		<Modal isOpen isDismissable={false} isBusy={save.isPending} onOpenChange={(open) => !open && onClose()} title={id === null ? c.newGroup : c.editGroup} footer={<Button isPending={save.isPending} isDisabled={!title.trim() || members.length === 0} onPress={() => save.mutate()}>{t.common.save}</Button>}>
			<div className="flex flex-col gap-4">
				{error ? <Notice tone="danger" role="alert">{error.message}</Notice> : null}
				<TextField label={c.groupTitle} value={title} onChange={setTitle} maxLength={80} isRequired />
				<MultiSelect label={c.members} value={members} onChange={setMembers} options={students.map((one) => ({ value: String(one.id), label: one.name }))} />
				<SwitchField label={c.membersWrite} description={c.membersWriteHint} value={writes} onChange={setWrites} />
				{id === null ? null : <SwitchField label={c.groupClosed} description={c.groupClosedHint} value={closed} onChange={setClosed} />}
				<p className="text-sm text-muted">{c.groupNote}</p>
				{id === null ? null : <Button variant="danger-soft" onPress={() => setDeleting(true)}>{c.deleteGroup}</Button>}
			</div>
			<ConfirmDialog isOpen={deleting} onOpenChange={setDeleting} tone="danger" title={c.deleteGroupTitle} description={c.deleteGroupBody} confirmLabel={c.deleteGroup} isPending={remove.isPending} onConfirm={() => remove.mutate()} />
		</Modal>
	);
}
