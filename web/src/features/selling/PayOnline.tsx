import { useMutation } from "@tanstack/react-query";
import { Button, Notice } from "@nyxon/nasim";
import { t } from "@/strings";
import { type PayFor, startPayment } from "./api";

/** Leaves for the bank's own page; the server decides the amount. */
export function PayOnline({ what, isDisabled }: { what: PayFor; isDisabled?: boolean }) {
	const start = useMutation({ mutationFn: () => startPayment(what), onSuccess: ({ url }) => window.location.assign(url) });
	return (
		<>
			{start.isError ? <Notice tone="danger" role="alert" className="basis-full">{start.error.message}</Notice> : null}
			<Button size="sm" isDisabled={isDisabled} isPending={start.isPending || start.isSuccess} onPress={() => start.mutate()}>{t.gateway.pay}</Button>
		</>
	);
}
