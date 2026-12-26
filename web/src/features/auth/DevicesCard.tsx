import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button, Notice, SectionCard } from "@nyxon/nasim";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import { endOtherDevices, otherDevicesQuery } from "./api";

const a = t.account;

/** A sign-in lasts a year, so a lost or borrowed phone needs a way to be shut out. */
export function DevicesCard() {
	const queryClient = useQueryClient();
	const count = useQuery(otherDevicesQuery).data?.count;
	const end = useMutation({ mutationFn: endOtherDevices, onSuccess: () => queryClient.invalidateQueries({ queryKey: otherDevicesQuery.queryKey }) });
	if (count === undefined) return null;
	return (
		<SectionCard title={a.devices} description={count ? fill(a.devicesSome, { n: formatNumber(count) }) : a.devicesNone}>
			{end.isError ? <Notice tone="danger" role="alert">{end.error.message}</Notice> : null}
			{end.isSuccess ? <Notice tone="success" role="status">{end.data.message}</Notice> : null}
			{count ? <Button variant="secondary" isPending={end.isPending} onPress={() => end.mutate()}>{a.devicesEnd}</Button> : null}
		</SectionCard>
	);
}
