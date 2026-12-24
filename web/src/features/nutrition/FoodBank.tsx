import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button, ConfirmDialog, ErrorState, Notice, RowActions, SearchBox, SectionCard, TableSkeleton } from "@nyxon/nasim";
import { useState } from "react";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import { deleteFood, foodsQuery } from "./api";
import { FoodDialog } from "./FoodDialog";
import { describeFood, findFoods } from "./foodText";
import type { Food } from "./week";

const f = t.nutrition.food;
const SHOWN = 20;

/** The coach's own food table. */
export function FoodBank() {
	const queryClient = useQueryClient();
	const query = useQuery(foodsQuery);
	const [text, setText] = useState("");
	const [editing, setEditing] = useState<Food | "new" | null>(null);
	const [removing, setRemoving] = useState<Food | null>(null);
	const remove = useMutation({ mutationFn: (food: Food) => deleteFood(food.id), onSuccess: async () => { setRemoving(null); await queryClient.invalidateQueries({ queryKey: foodsQuery.queryKey }); } });
	const found = text.trim() ? findFoods(query.data ?? [], text, Number.POSITIVE_INFINITY) : (query.data ?? []);
	return (
		<SectionCard title={f.bank} description={f.bankHint} actions={<Button size="sm" variant="secondary" onPress={() => setEditing("new")}>{f.add}</Button>}>
			{query.isError ? <ErrorState onRetry={() => void query.refetch()} /> : query.isPending ? <TableSkeleton /> : (
				<div className="flex flex-col gap-4">
					<SearchBox label={f.search} value={text} onChange={setText} />
					{found.length === 0 ? <p className="text-sm text-muted">{query.data.length === 0 ? f.empty : f.notFound}</p> : (
						<ul className="flex flex-col">
							{found.slice(0, SHOWN).map((food) => (
								<li key={food.id} className="flex items-center justify-between gap-3 border-t border-separator py-2 first:border-t-0">
									<span className="flex min-w-0 flex-col"><bdi className="font-medium">{food.name}</bdi><span className="text-xs text-muted">{describeFood(food)}</span></span>
									<RowActions label={fill(t.workouts.actionsOf, { name: food.name })} items={[{ id: "edit", label: t.common.edit }, { id: "remove", label: t.common.delete, tone: "danger" }]} onAction={(id) => (id === "edit" ? setEditing(food) : setRemoving(food))} />
								</li>
							))}
						</ul>
					)}
					{found.length > SHOWN ? <p className="text-sm text-muted">{fill(f.more, { n: formatNumber(found.length - SHOWN) })}</p> : null}
				</div>
			)}
			{editing ? <FoodDialog food={editing === "new" ? null : editing} onClose={() => setEditing(null)} /> : null}
			<ConfirmDialog isOpen={removing !== null} onOpenChange={(isOpen) => !isOpen && setRemoving(null)} tone="danger" title={fill(f.removeTitle, { name: removing?.name ?? "" })} description={f.removeBody} confirmLabel={t.manage.deleteGo} isPending={remove.isPending} onConfirm={() => { if (removing) remove.mutate(removing); }}>
				{remove.isError ? <Notice tone="danger" role="alert">{remove.error.message}</Notice> : null}
			</ConfirmDialog>
		</SectionCard>
	);
}
