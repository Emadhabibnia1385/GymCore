import { useMutation, useQuery } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";
import { Button, Notice, PageSkeleton } from "@nyxon/nasim";
import { AccountForm, type Me } from "@/features/auth";
import { fill, t } from "@/strings";
import { acceptInvite, checkInvite } from "./api";

const w = t.welcome;

/** The page an invited coach lands on: choose a username and password, and the panel is theirs. */
export function WelcomeForm({ token, onDone }: { token: string; onDone: (me: Me) => void }) {
	const navigate = useNavigate();
	const invite = useQuery({ queryKey: ["welcome", token], queryFn: () => checkInvite(token), retry: false, staleTime: Infinity });
	const accept = useMutation({ mutationFn: (values: { username: string; password: string }) => acceptInvite({ token, ...values }), onSuccess: onDone });
	if (invite.isPending) return <PageSkeleton />;
	if (invite.isError) {
		return (
			<div className="flex flex-col gap-4">
				<h1 className="text-3xl font-bold">{w.bad}</h1>
				<Notice tone="warning" role="alert">{invite.error.message}</Notice>
				<Button size="lg" variant="secondary" onPress={() => void navigate({ to: "/login" })}>{w.toLogin}</Button>
			</div>
		);
	}
	return (
		<div className="flex flex-col gap-6">
			<div className="flex flex-col gap-1">
				<h1 className="text-3xl font-bold">{fill(w.title, { name: invite.data.name })}</h1>
				<p className="text-muted">{w.hint}</p>
			</div>
			<AccountForm submit={w.submit} error={accept.error} onSubmit={(values) => accept.mutate(values)} />
		</div>
	);
}
