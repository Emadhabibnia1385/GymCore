import { useQuery } from "@tanstack/react-query";
import { Button, ErrorState, PageHeader, PageSkeleton } from "@nyxon/nasim";
import { SendButton, sendProgram } from "@/features/programs";
import { download } from "@/shared/download";
import { t } from "@/strings";
import { myNutritionQuery } from "./api";
import { PlanView } from "./PlanView";

export function MyNutritionPage({ id }: { id: number }) {
	const query = useQuery(myNutritionQuery(id));
	if (query.isPending) return <PageSkeleton />;
	if (query.isError) return <ErrorState as="h1" onRetry={() => void query.refetch()} />;
	const plan = query.data;
	const program = plan.program_id;
	return (
		<div className="flex flex-col gap-4">
			<PageHeader
				title={plan.title}
				description={plan.date}
				backHref="/programs"
				actions={
					<div className="flex flex-wrap items-start gap-2">
						<Button size="sm" onPress={() => download(`/api/me/nutrition/${id}/pdf?download=true`)}>{t.nutrition.download}</Button>
						{program ? <SendButton send={() => sendProgram(program)} /> : null}
					</div>
				}
			/>
			<PlanView plan={plan} />
		</div>
	);
}
