import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Notice, SectionCard, SwitchField } from "@nyxon/nasim";
import { t } from "@/strings";
import { saveSmsChoice, smsChoiceQuery } from "./api";

const s = t.sms;

/** On the student's account page: whether text messages may reach them. */
export function SmsChoice() {
	const queryClient = useQueryClient();
	const { data } = useQuery(smsChoiceQuery);
	const save = useMutation({ mutationFn: saveSmsChoice, onSuccess: (saved) => queryClient.setQueryData(smsChoiceQuery.queryKey, saved) });
	if (!data?.available) return null;
	return (
		<SectionCard title={s.choice} description={s.choiceHint}>
			{save.isError ? <Notice tone="danger" role="alert">{save.error.message}</Notice> : null}
			<SwitchField label={s.choiceOn} value={save.isPending ? save.variables : data.on} onChange={(on) => save.mutate(on)} />
		</SectionCard>
	);
}
