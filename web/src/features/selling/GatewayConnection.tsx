import { useMutation } from "@tanstack/react-query";
import { Button, ConfirmDialog, LtrText, Notice, SectionCard, SelectField, StatusChip, SwitchField, TextField } from "@nyxon/nasim";
import { useState } from "react";
import { t } from "@/strings";
import type { Gateway, GatewayName } from "./api";

const g = t.gateway;

type Calls = {
	connect: (body: { provider: GatewayName; code: string }) => Promise<Gateway>;
	turn: (on: boolean) => Promise<Gateway>;
	disconnect: () => Promise<Gateway>;
};

/** Connect a bank gateway, switch it on, or take it off: the coach's own, or the platform's. */
export function GatewayConnection({ data, calls, onSaved: put, turnOn, turnOnHint, removeBody }: { data: Gateway; calls: Calls; onSaved: (saved: Gateway) => void; turnOn: string; turnOnHint: string; removeBody: string }) {
	const [provider, setProvider] = useState<GatewayName>(data.provider || "zarinpal");
	const [code, setCode] = useState("");
	const [isChanging, setChanging] = useState(false);
	const [isRemoving, setRemoving] = useState(false);
	const save = useMutation({ mutationFn: calls.connect, onSuccess: (saved) => { put(saved); setCode(""); setChanging(false); } });
	const turn = useMutation({ mutationFn: calls.turn, onSuccess: put });
	const remove = useMutation({ mutationFn: calls.disconnect, onSuccess: put, onSettled: () => setRemoving(false) });
	const error = save.error ?? turn.error ?? remove.error;
	const isConnected = data.code_end !== "";
	return (
		<SectionCard title={g.connection} actions={<StatusChip size="sm" tone={data.on ? "success" : "neutral"} label={data.on ? g.on : g.off} />}>
			<div className="flex flex-col gap-4">
				{error ? <Notice tone="danger" role="alert">{error.message}</Notice> : null}
				{data.has_address ? null : <Notice tone="warning">{g.noAddress}</Notice>}
				{isConnected && !isChanging ? (
					<>
						<p>{g.names[data.provider as GatewayName]} · <LtrText>{`…${data.code_end}`}</LtrText></p>
						<SwitchField label={turnOn} description={turnOnHint} value={turn.isPending ? turn.variables : data.on} onChange={(on) => turn.mutate(on)} />
						<div className="flex flex-wrap gap-2">
							<Button size="sm" variant="secondary" onPress={() => setChanging(true)}>{g.change}</Button>
							<Button size="sm" variant="danger-soft" onPress={() => setRemoving(true)}>{g.remove}</Button>
						</div>
					</>
				) : (
					<>
						<SelectField label={g.provider} value={provider} onChange={(value) => setProvider(value as GatewayName)} options={(["zarinpal", "zibal"] as const).map((value) => ({ value, label: g.names[value] }))} />
						<ol className="flex list-decimal flex-col gap-2 ps-5 text-sm text-muted">{g.steps[provider].map((step) => <li key={step}>{step}</li>)}</ol>
						<TextField label={g.code} value={code} onChange={setCode} type="password" dir="ltr" autoComplete="off" maxLength={100} />
						<div className="flex flex-wrap gap-2">
							<Button isDisabled={code.trim().length < 10} isPending={save.isPending} onPress={() => save.mutate({ provider, code: code.trim() })}>{g.connect}</Button>
							{isChanging ? <Button variant="secondary" onPress={() => { setChanging(false); setCode(""); }}>{t.common.cancel}</Button> : null}
						</div>
					</>
				)}
			</div>
			<ConfirmDialog isOpen={isRemoving} onOpenChange={setRemoving} tone="danger" title={g.removeTitle} description={removeBody} confirmLabel={g.remove} isPending={remove.isPending} onConfirm={() => remove.mutate()} />
		</SectionCard>
	);
}
