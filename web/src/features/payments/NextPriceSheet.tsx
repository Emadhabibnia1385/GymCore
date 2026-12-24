import { useMutation, useQueryClient } from "@tanstack/react-query";
import { BottomSheet, Button, Notice, SwitchField } from "@nyxon/nasim";
import { useState } from "react";
import { AmountField } from "@/shared/AmountField";
import { fill, t } from "@/strings";
import { setNextPrice } from "./api";

const p = t.pay;
/** `tuition` and `gymFee` are what the boxes start with: the agreed next price, or today's. */
export type PriceTarget = { courseId: number; name: string; tuition: number; gymFee: number; term: boolean };

export function NextPriceSheet({ target, onClose }: { target: PriceTarget | null; onClose: () => void }) {
	return (
		<BottomSheet isOpen={target !== null} onOpenChange={(open) => !open && onClose()} title={target ? fill(p.setPriceFor, { name: target.name }) : ""}>
			{target ? <Form key={target.courseId} target={target} onClose={onClose} /> : null}
		</BottomSheet>
	);
}

function Form({ target, onClose }: { target: PriceTarget; onClose: () => void }) {
	const queryClient = useQueryClient();
	const [tuition, setTuition] = useState<number | undefined>(target.tuition);
	const [gymFee, setGymFee] = useState<number | undefined>(target.gymFee);
	const [tell, setTell] = useState(true);
	const save = useMutation({
		mutationFn: () => setNextPrice(target.courseId, { tuition: tuition ?? 0, gym_fee: gymFee ?? 0, tell }),
		onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin"] }),
	});
	// The answer says whether the student could be told, so it stays until it is read.
	if (save.isSuccess) {
		return (
			<div className="flex flex-col gap-4">
				<Notice tone="success" role="status">{save.data.message}</Notice>
				<Button size="lg" onPress={onClose}>{t.common.close}</Button>
			</div>
		);
	}
	return (
		<div className="flex flex-col gap-4">
			<p className="text-sm text-muted">{p.setPriceHint}</p>
			{save.isError ? <Notice tone="danger" role="alert">{save.error.message}</Notice> : null}
			<AmountField label={p.tuition} value={tuition} onChange={setTuition} />
			{target.term ? null : <AmountField label={p.gymFee} value={gymFee} onChange={setGymFee} />}
			<SwitchField label={p.tell} value={tell} onChange={setTell} />
			<Button size="lg" isDisabled={!tuition && !gymFee} isPending={save.isPending} onPress={() => save.mutate()}>{t.common.save}</Button>
		</div>
	);
}
