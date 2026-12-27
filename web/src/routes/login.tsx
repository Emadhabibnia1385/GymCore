import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { createFileRoute, redirect, useNavigate } from "@tanstack/react-router";
import { Button, Collapsible, Notice } from "@nyxon/nasim";
import { useState } from "react";
import {
	loginConfigQuery,
	BotLoginButton,
	loginDev,
	meQuery,
	PasswordLoginForm,
	RegisterForm,
	type Me,
} from "@/features/auth";
import { Contacts, LoginPoster, NyxonCredit } from "@/features/brand";
import { PanelFinder } from "@/features/platform";
import { ApiError } from "@/shared/api";
import { type OrderSearch, orderSearch } from "@/shared/orderSearch";
import { t } from "@/strings";

export const Route = createFileRoute("/login")({
	// `?order=true` is the address a website can link to: sign up or in, then the order form, with
	// the `product` and the discount `code` of the link in it.
	validateSearch: (search: Record<string, unknown>): { order?: boolean } & OrderSearch => (search.order === true || search.order === "true" ? { order: true, ...orderSearch(search) } : {}),
	// Already signed in on this device: straight to the app.
	beforeLoad: async ({ context, search }) => {
		const me = await context.queryClient.fetchQuery(meQuery).catch(() => null);
		if (me) throw search.order && me.role === "student" ? redirect({ to: "/order", search: orderSearch(search) }) : redirect({ to: "/" });
	},
	component: Login,
});

function Login() {
	const queryClient = useQueryClient();
	const navigate = useNavigate();
	const { order = false, product, code } = Route.useSearch();
	const config = useQuery(loginConfigQuery);
	const [mode, setMode] = useState<"in" | "up">(() => (order ? "up" : "in"));

	async function signedIn(me: Me) {
		queryClient.setQueryData(meQuery.queryKey, me);
		await (order && me.role === "student" ? navigate({ to: "/order", search: { product, code } }) : navigate({ to: "/" }));
	}
	const dev = useMutation({ mutationFn: (who: "coach" | "student") => loginDev(who === "student"), onSuccess: signedIn });
	const canSignUp = config.data?.registration_open ?? false;

	const signingUp = mode === "up" && canSignUp;

	// No panel at this address, or its owner closed it: say so, with no form that could never work.
	const refused = config.error instanceof ApiError && config.error.status < 500 ? config.error.message : null;

	if (config.data?.only_platform) {
		return (
			<main className="grid min-h-dvh grid-rows-[auto_1fr] lg:grid-cols-2 lg:grid-rows-1">
				<LoginPoster />
				<div className="flex flex-col items-center gap-8 px-page pt-8 pb-6">
					<div className="my-auto flex w-full max-w-sm flex-col gap-6">
						<PanelFinder />
						<Collapsible title={t.finder.owner}><PasswordLoginForm onDone={signedIn} /></Collapsible>
					</div>
					<Contacts className="text-muted lg:hidden" />
					<NyxonCredit />
				</div>
			</main>
		);
	}

	return (
		<main className="grid min-h-dvh grid-rows-[auto_1fr] lg:grid-cols-2 lg:grid-rows-1">
			<LoginPoster />
			<div className="flex flex-col items-center gap-8 px-page pt-8 pb-6">
				{refused ? <div className="my-auto"><Notice tone="warning" role="alert">{refused}</Notice></div> : (
				<div className="my-auto flex w-full max-w-sm flex-col gap-6">
					<div className="flex flex-col gap-1">
						<h1 className="text-3xl font-bold">{order ? t.order.loginTitle : signingUp ? t.login.welcomeUp : t.login.welcome}</h1>
						<p className="text-muted">{order ? t.order.loginHint : t.login.hint}</p>
					</div>
					{signingUp ? <RegisterForm onDone={signedIn} /> : <PasswordLoginForm onDone={signedIn} />}
					{signingUp ? null : (
						<Collapsible title={t.login.forgot}>
							<div className="flex flex-col gap-3 text-sm text-muted">
								<p>{t.login.forgotBody}</p>
								<Contacts />
								{config.data?.bot_username ? <p>{t.login.forgotBot}</p> : null}
							</div>
						</Collapsible>
					)}
					{config.data?.orders_open && !order ? (
						<Button fullWidth size="lg" variant="secondary" onPress={() => { setMode("up"); void navigate({ to: "/login", search: { order: true } }); }}>{t.order.loginAction}</Button>
					) : null}
					{config.data?.coach_signup && !order ? <Button fullWidth size="lg" variant="secondary" onPress={() => void navigate({ to: "/start" })}>{t.start.login}</Button> : null}
					<div className="flex items-center gap-3 text-sm text-muted before:h-px before:flex-1 before:bg-separator after:h-px after:flex-1 after:bg-separator">{t.login.or}</div>
					{dev.isError ? (
						<Notice tone="danger" title={t.login.failed} role="alert">
							{dev.error.message}
						</Notice>
					) : null}
					{config.data?.dev_login ? (
						<div className="flex flex-col gap-2">
							<Button fullWidth size="lg" variant="secondary" isPending={dev.isPending} onPress={() => dev.mutate("coach")}>
								{t.login.dev}
							</Button>
							<Button fullWidth size="lg" variant="secondary" isPending={dev.isPending} onPress={() => dev.mutate("student")}>
								{t.login.devStudent}
							</Button>
						</div>
					) : config.data && !config.data.bot_username ? (
						canSignUp ? <Button fullWidth size="lg" variant="secondary" onPress={() => setMode(mode === "up" ? "in" : "up")}>{mode === "up" ? t.login.signIn : t.login.signUp}</Button> : null
					) : (
						<BotLoginButton
							onDone={(me) => void signedIn(me)}
							// Sign-in and sign-up each offer only the other one, right beside the Telegram button.
							aside={canSignUp ? <Button size="lg" variant="secondary" onPress={() => setMode(mode === "up" ? "in" : "up")}>{mode === "up" ? t.login.signIn : t.login.signUp}</Button> : undefined}
						/>
					)}
				</div>
				)}
				<Contacts className="text-muted lg:hidden" />
				<NyxonCredit />
			</div>
		</main>
	);
}
