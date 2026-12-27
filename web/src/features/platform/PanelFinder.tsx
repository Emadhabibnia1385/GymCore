import { useQuery } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";
import { Button, Collapsible, LtrText, TextField } from "@nyxon/nasim";
import { useState } from "react";
import { fill, t } from "@/strings";
import { offerQuery } from "./api";

const f = t.finder;

/** The sign-in page of the platform's own address: a coach goes on to their panel's. */
export function PanelFinder() {
	const navigate = useNavigate();
	const offer = useQuery(offerQuery).data;
	const [typed, setTyped] = useState("");
	const domain = offer?.domain ?? "";
	// The whole address may be pasted, or only its first part written.
	const slug = typed.trim().toLowerCase().replace(/^https?:\/\//, "").split(/[./]/)[0] ?? "";
	const isRight = domain !== "" && /^[a-z][a-z0-9-]{2,29}$/.test(slug);
	return (
		<div className="flex flex-col gap-6">
			<div className="flex flex-col gap-1">
				<h1 className="text-3xl font-bold">{f.title}</h1>
				<p className="text-muted">{f.hint}</p>
			</div>
			<form className="flex flex-col gap-4" onSubmit={(event) => { event.preventDefault(); if (isRight) window.location.assign(`https://${slug}.${domain}/login`); }}>
				<TextField label={f.slug} value={typed} onChange={setTyped} dir="ltr" autoComplete="off" maxLength={120} description={slug ? <LtrText>{`${slug}.${domain}`}</LtrText> : undefined} />
				<Button type="submit" size="lg" fullWidth isDisabled={!isRight}>{f.go}</Button>
			</form>
			<Button size="lg" fullWidth variant="secondary" onPress={() => void navigate({ to: "/start" })}>{f.none}</Button>
			<Collapsible title={f.lost}>
				<div className="flex flex-col gap-3 text-sm text-muted">
					<p>{fill(f.lostBody, { domain })}</p>
					{offer?.support ? <p>{fill(t.subscription.contact, { support: `\u2068${offer.support}\u2069` })}</p> : null}
				</div>
			</Collapsible>
		</div>
	);
}
