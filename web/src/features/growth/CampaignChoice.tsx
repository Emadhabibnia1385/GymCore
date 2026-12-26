import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Notice, SectionCard, SwitchField } from "@nyxon/nasim";
import { t } from "@/strings";
import { campaignChoiceQuery, saveCampaignChoice } from "./api";

const g = t.growth;

/** On the student's account page: whether campaigns may reach them. */
export function CampaignChoice() {
	const queryClient = useQueryClient();
	const { data } = useQuery(campaignChoiceQuery);
	const save = useMutation({ mutationFn: saveCampaignChoice, onSuccess: (saved) => queryClient.setQueryData(campaignChoiceQuery.queryKey, saved) });
	if (!data) return null;
	return (
		<SectionCard title={g.choice} description={g.choiceHint}>
			{save.isError ? <Notice tone="danger" role="alert">{save.error.message}</Notice> : null}
			<SwitchField label={g.choiceOn} value={save.isPending ? save.variables : data.on} onChange={(on) => save.mutate(on)} />
		</SectionCard>
	);
}
