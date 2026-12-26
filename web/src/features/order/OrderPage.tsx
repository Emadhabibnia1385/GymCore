import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate } from "@tanstack/react-router";
import { Button, ErrorState, Notice, NumberField, PageHeader, PageSkeleton, SectionCard, SelectField, TextField } from "@nyxon/nasim";
import { useState } from "react";
import { slidesQuery } from "@/features/banners";
import { Appear } from "@/shared/Appear";
import { FilePick } from "@/shared/FilePick";
import { formatToman } from "@/shared/format";
import { ScrollChips } from "@/shared/ScrollChips";
import { fill, t } from "@/strings";
import { type Answers, type Facts, type OrderForm, orderFormQuery, placeOrder } from "./api";
import { BirthField } from "./BirthField";
import { ClassRequest } from "./ClassRequest";
import { CouponCard } from "./CouponCard";
import { OrderHero, START } from "./OrderHero";
import { Questions } from "./Questions";

const o = t.order;
const b = t.body;
const SIZES = ["chest", "waist", "abdomen", "hip", "thigh", "calf", "biceps", "wrist"] as const;

export type OrderTab = "online" | "class";

/** Everything a student can start here: a course for sale, or a class arranged with the coach. */
export function OrderPage({ tab: asked, product, code, onTab }: { tab?: OrderTab; product?: number; code?: string; onTab: (tab: OrderTab) => void }) {
	const { data, isPending, isError, refetch } = useQuery(orderFormQuery);
	const slides = useQuery(slidesQuery("ORDER")).data ?? [];
	if (isPending) return <PageSkeleton />;
	if (isError) return <ErrorState as="h1" onRetry={() => void refetch()} />;
	// With nothing for sale there is nothing to choose between.
	const online = data.products.length > 0;
	const tab = online ? (asked ?? "online") : "class";
	return (
		<div className="flex flex-col gap-4">
			<PageHeader title={o.title} description={online ? o.hint : t.request.hint} />
			<OrderHero title={data.title} text={data.text} slides={slides} />
			{online ? <ScrollChips label={o.title} value={tab} onChange={(value) => onTab(value as OrderTab)} options={(["online", "class"] as const).map((value) => ({ value, label: o.tabs[value] }))} /> : null}
			<div id={START} className="scroll-mt-20"><Appear id={tab} className="flex flex-col gap-4">{tab === "online" ? <Form form={data} product={product} code={code} /> : <ClassRequest />}</Appear></div>
		</div>
	);
}

function Form({ form, product, code }: { form: OrderForm; product?: number; code?: string }) {
	const queryClient = useQueryClient();
	const navigate = useNavigate();
	const [productId, setProductId] = useState<number | null>(() => form.products.find((one) => one.id === product || form.products.length === 1)?.id ?? null);
	const [facts, setFacts] = useState<Facts>(form.known);
	const [phone, setPhone] = useState("");
	const [sizes, setSizes] = useState<Record<string, number | null>>({});
	const [answers, setAnswers] = useState<Answers>({});
	const [photos, setPhotos] = useState<(File | null)[]>([null, null, null]);
	const [coupon, setCoupon] = useState(code ?? "");
	const set = (patch: Partial<Facts>) => setFacts((now) => ({ ...now, ...patch }));
	const send = useMutation({
		mutationFn: (product: number) => placeOrder({ ...facts, product_id: product, phone: phone.trim() || null, sizes, answers, coupon: coupon.trim() || null }, photos),
		onSuccess: async ({ photosFailed }) => {
			await queryClient.invalidateQueries({ queryKey: ["me"] });
			if (!photosFailed) await navigate({ to: "/" });
		},
	});
	const answered = form.questions.every((one) => !one.required || (answers[one.id]?.length ?? 0) > 0);
	const ready = productId !== null && facts.gender && facts.birth_date && facts.height_cm && facts.weight && answered && (!form.ask_phone || phone.trim());

	if (send.isSuccess) {
		return (
			<Notice tone="warning" role="status">
				<span className="flex flex-col items-start gap-3">
					{o.photoFailed}
					<Link to="/" className="text-accent underline">{o.toHome}</Link>
				</span>
			</Notice>
		);
	}
	return (
		<>
			<SectionCard title={o.pick}>
				<div role="radiogroup" aria-label={o.pick} className="grid grid-cols-1 gap-2 sm:grid-cols-2">
					{form.products.map((one) => {
						const chosen = one.id === productId;
						return (
							<button key={one.id} type="button" role="radio" aria-checked={chosen} onClick={() => setProductId(one.id)} className={`flex min-h-14 items-start justify-between gap-3 rounded-field border p-4 text-start outline-none transition-colors focus-visible:ring-2 focus-visible:ring-accent ${chosen ? "border-accent bg-accent/10" : "border-border hover:bg-surface-secondary"}`}>
								<span className="flex min-w-0 flex-col gap-1">
									<span className="font-medium">{one.title}</span>
									<span className="text-sm">{formatToman(one.price)}</span>
									{one.description ? <span className="whitespace-pre-line text-sm text-muted">{one.description}</span> : null}
								</span>
								<span aria-hidden className={`size-5 shrink-0 rounded-full border-2 ${chosen ? "border-accent bg-accent" : "border-border"}`} />
							</button>
						);
					})}
				</div>
			</SectionCard>
			<SectionCard title={o.about}>
				<div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
					{form.ask_phone ? <TextField label={o.phone} value={phone} onChange={setPhone} dir="ltr" inputMode="tel" autoComplete="tel" maxLength={40} isRequired /> : null}
					<SelectField label={b.gender} isRequired value={facts.gender} onChange={(value) => set({ gender: value as Facts["gender"] })} options={[{ value: "MALE", label: b.male }, { value: "FEMALE", label: b.female }]} />
					<BirthField value={facts.birth_date} onChange={(birth_date) => set({ birth_date })} />
					<NumberField label={b.height} isRequired value={facts.height_cm ?? undefined} minValue={50} maxValue={260} onChange={(value) => set({ height_cm: value ?? null })} reportWhileTyping hideSteppers />
					<NumberField label={t.calories.weight} isRequired value={facts.weight ?? undefined} minValue={20} maxValue={400} formatOptions={{ maximumFractionDigits: 1 }} onChange={(value) => set({ weight: value ?? null })} reportWhileTyping hideSteppers />
					<TextField label={b.job} value={facts.job ?? ""} onChange={(job) => set({ job })} maxLength={150} />
				</div>
			</SectionCard>
			{form.questions.length ? <SectionCard title={o.questions}><Questions questions={form.questions} answers={answers} onChange={setAnswers} /></SectionCard> : null}
			<SectionCard title={o.sizes} description={o.sizesHint}>
				<div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
					{SIZES.map((key) => <NumberField key={key} label={b.fields[key]} value={sizes[key] ?? undefined} minValue={5} maxValue={300} formatOptions={{ maximumFractionDigits: 1 }} onChange={(value) => setSizes((now) => ({ ...now, [key]: value ?? null }))} reportWhileTyping hideSteppers />)}
				</div>
			</SectionCard>
			<SectionCard title={o.photos} description={o.photosHint}>
				<div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
					{photos.map((file, index) => <FilePick key={index} label={fill(b.photo, { n: index + 1 })} file={file} accept="image/png,image/jpeg,image/webp" onChange={(next) => setPhotos((now) => now.map((old, at) => (at === index ? next : old)))} />)}
				</div>
			</SectionCard>
			<CouponCard product={form.products.find((one) => one.id === productId) ?? null} code={coupon} onCode={setCoupon} />
			{send.isError ? <Notice tone="danger" role="alert">{send.error.message}</Notice> : null}
			{ready ? null : <p className="text-sm text-muted">{o.missing}</p>}
			<Button size="lg" isDisabled={!ready} isPending={send.isPending} onPress={() => { if (productId !== null) send.mutate(productId); }}>{o.submit}</Button>
		</>
	);
}
