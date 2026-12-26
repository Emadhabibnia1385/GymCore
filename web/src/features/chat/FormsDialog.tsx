import { useQuery } from "@tanstack/react-query";
import { ErrorState, LinkList, Modal } from "@nyxon/nasim";
import { useState } from "react";
import { fill, t } from "@/strings";
import { type FormRow, formsQuery } from "./api";
import { VideoView } from "./VideoView";

const c = t.chat;

/** Exercise videos nobody has judged yet, the longest waiting first. */
export function FormsDialog({ onClose }: { onClose: () => void }) {
	const { data, isPending, isError, refetch } = useQuery(formsQuery);
	const [row, setRow] = useState<FormRow | null>(null);
	if (row) return <VideoView side="coach" chat={row.chat_id} message={row.message} title={row.student} onClose={() => setRow(null)} />;
	return (
		<Modal isOpen onOpenChange={(open) => !open && onClose()} title={c.forms}>
			{isError ? <ErrorState onRetry={() => void refetch()} /> : (
				<LinkList aria-label={c.forms} isLoading={isPending} emptyText={c.formsNone} items={(data ?? []).map((one) => ({ id: String(one.message.id), label: one.student, description: fill(c.formOf, { exercise: one.message.exercise ?? "" }), onPress: () => setRow(one) }))} />
			)}
		</Modal>
	);
}
