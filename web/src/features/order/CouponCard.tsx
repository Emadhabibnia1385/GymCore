import { useQuery } from "@tanstack/react-query";
import { Button, KeyValueList, Notice, SectionCard, TextField } from "@nyxon/nasim";
import { useState } from "react";
import { formatToman } from "@/shared/format";
import { t } from "@/strings";
import { type OrderForm, quoteQuery } from "./api";

const o = t.order;

/** The discount code and what is left to pay. The server works the price out, here and again on the
 *  order, which carries whatever is typed: a code nobody pressed «اعمال» on still counts. */
export function CouponCard({ product, code, onCode }: { product: OrderForm["products"][number] | null; code: string; onCode: (code: string) => void }) {
	const [applied, setApplied] = useState(code);
	const quote = useQuery({ ...quoteQuery(product?.id ?? 0, applied), enabled: product !== null && applied !== "" });
	const typed = code.trim();
	const shown = applied !== "" && applied === typed;
	return (
		<SectionCard title={o.coupon} description={product ? o.couponHint : o.couponPick}>
			<div className="flex flex-col gap-4">
				<div className="flex items-end gap-2">
					<div className="min-w-0 flex-1"><TextField label={o.coupon} value={code} onChange={onCode} dir="ltr" maxLength={40} autoComplete="off" /></div>
					<Button variant="secondary" isDisabled={!product || !typed || shown} isPending={shown && quote.isFetching} onPress={() => setApplied(typed)}>{o.couponApply}</Button>
				</div>
				{quote.isError && shown ? <Notice tone="danger" role="alert">{quote.error.message}</Notice> : null}
				{product ? (
					<KeyValueList
						items={quote.data && shown ? [
							{ label: o.price, value: formatToman(quote.data.price), numeric: true },
							{ label: o.discount, value: formatToman(quote.data.discount), numeric: true },
							{ label: o.total, value: formatToman(quote.data.total), numeric: true },
						] : [{ label: o.total, value: formatToman(product.price), numeric: true }]}
					/>
				) : null}
			</div>
		</SectionCard>
	);
}
