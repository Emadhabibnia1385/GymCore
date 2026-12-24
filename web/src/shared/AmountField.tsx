import { NumberField } from "@nyxon/nasim";
import { formatToman } from "@/shared/format";
import { fill, t } from "@/strings";

/** Below this an amount was almost surely typed in thousands of Toman. */
const SMALL = 100_000;

/** Whole Toman, read back under the box: 6000 typed for six million is seen before it is saved. */
export function AmountField({ label, value, onChange, description, allowNegative }: { label: string; value: number | undefined; onChange: (value: number | undefined) => void; description?: string; allowNegative?: boolean }) {
	const read = value ? fill(Math.abs(value) < SMALL ? t.pay.tooSmall : t.pay.inWords, { amount: formatToman(value) }) : description;
	return <NumberField label={label} description={read} value={value} onChange={onChange} minValue={allowNegative ? undefined : 0} formatOptions={{ useGrouping: true }} reportWhileTyping hideSteppers />;
}
