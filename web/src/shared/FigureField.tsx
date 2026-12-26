import { NumberField } from "@nyxon/nasim";
import { useState } from "react";
import { fill, t } from "@/strings";
import { formatNumber } from "./format";

type Props = { label: string; value: number | null | undefined; onChange: (value: number | null) => void; min: number; max: number; isDecimal?: boolean; isRequired?: boolean };

/**
 * A measure with limits, typed freely. NumberField's own minValue lifts each half-typed figure to the least
 * one (a height begun with 1 became 50), so the limits are only said here: too much at once, too little on leaving.
 */
export function FigureField({ label, value, onChange, min, max, isDecimal = false, isRequired }: Props) {
	const [left, setLeft] = useState(false);
	const wrong = value != null && (value > max || (left && value < min));
	return (
		<NumberField
			label={label}
			isRequired={isRequired}
			value={value ?? undefined}
			onChange={(next) => { setLeft(false); onChange(next ?? null); }}
			onBlur={() => setLeft(true)}
			errorMessage={wrong ? fill(t.common.between, { min: formatNumber(min), max: formatNumber(max) }) : null}
			minValue={0}
			formatOptions={{ maximumFractionDigits: isDecimal ? 1 : 0 }}
			reportWhileTyping
			hideSteppers
		/>
	);
}
