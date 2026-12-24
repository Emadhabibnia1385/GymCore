import { useMutation, useQuery } from "@tanstack/react-query";
import { BottomSheet, Button, ErrorState, Notice, Tabs } from "@nyxon/nasim";
import { apiFetch } from "@/shared/api";
import { formatNumber } from "@/shared/format";
import { t } from "@/strings";

const k = t.avatar;
type Group = keyof typeof k.groups;
const GROUPS: Group[] = ["FEMALE", "MALE"];
const address = (key: string) => `/avatars/${key}.svg`;

/** The drawn athletes, to wear instead of a photo. A tap saves and closes. */
export function CharacterPicker({ base, current, isOpen, onClose, onChange }: { base: string; current: string | null; isOpen: boolean; onClose: () => void; onChange: () => void }) {
	const all = useQuery({ queryKey: ["avatars"], queryFn: () => apiFetch<Record<Group, string[]>>("/api/avatars"), enabled: isOpen, staleTime: Number.POSITIVE_INFINITY });
	const pick = useMutation({
		mutationFn: (character: string | null) => apiFetch(base, { method: "PUT", body: JSON.stringify({ character }) }),
		onSuccess: () => {
			onChange();
			onClose();
		},
	});
	const grid = (group: Group) => (
		<ul className="grid grid-cols-4 gap-3 sm:grid-cols-5">
			{(all.data?.[group] ?? []).map((key, index) => (
				<li key={key}>
					<button
						type="button"
						aria-label={k.one(k.groups[group], formatNumber(index + 1))}
						aria-pressed={address(key) === current}
						disabled={pick.isPending}
						onClick={() => pick.mutate(key)}
						className="block w-full rounded-full border-4 border-transparent outline-none transition hover:border-border focus-visible:ring-2 focus-visible:ring-accent aria-pressed:border-accent"
					>
						<img src={address(key)} alt="" loading="lazy" className="aspect-square w-full rounded-full" />
					</button>
				</li>
			))}
		</ul>
	);
	return (
		<BottomSheet isOpen={isOpen} onOpenChange={(open) => !open && onClose()} title={k.pickTitle}>
			<div className="flex flex-col gap-4">
				<p className="text-sm text-muted">{k.pickHint}</p>
				{pick.isError ? <Notice tone="danger" role="alert">{pick.error.message}</Notice> : null}
				{all.isError ? <ErrorState message={all.error.message} onRetry={() => void all.refetch()} /> : (
					<Tabs label={k.pickTitle} defaultSelectedKey={current?.includes("/male-") ? "MALE" : "FEMALE"} items={GROUPS.map((group) => ({ id: group, label: k.groups[group], content: grid(group) }))} />
				)}
				<Button variant="secondary" isPending={pick.isPending} onPress={() => pick.mutate(null)}>{k.auto}</Button>
			</div>
		</BottomSheet>
	);
}
