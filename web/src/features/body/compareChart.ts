import { formatNumber } from "@/shared/format";
import type { Measurement, Size } from "./api";

export const MAX_DATES = 5;
// The picture is a sheet of paper to save and send: white in both themes, so it cannot take its
// colours from the theme's tokens. The five series hues are in a fixed, colour-blind-checked order.
const SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"];
const INK = { paper: "#ffffff", strong: "#191919", soft: "#666666", line: "#e4e4e4" };
const W = 2200;
const H = 1160;
const PLOT = { left: 110, right: W - 50, top: 250, bottom: H - 150 };
/** The body from top to bottom, weight apart at the end. Nine groups are what the sheet has room for. */
const ORDER: Size[] = ["chest", "waist", "abdomen", "hip", "thigh", "calf", "biceps", "wrist", "weight"];

/** The measures worth a group: those at least one of the picked days has. */
export const measuresOf = (rows: readonly Measurement[]) => ORDER.filter((size) => rows.some((row) => row[size] !== null));

/** Round gridlines from zero to just above the tallest bar. */
export function gridlines(max: number): number[] {
	const step = [5, 10, 20, 25, 50, 100].find((one) => one * 6 >= max) ?? 100;
	return Array.from({ length: Math.ceil(max / step) + 1 }, (_, index) => index * step);
}

type Words = { title: string; units: string; fields: Record<Size, string> };

/** One group of bars per measure, one bar per picked day, every value written on its bar. */
export async function drawComparison(rows: readonly Measurement[], words: Words): Promise<Blob> {
	await Promise.all(["400 30px Vazirmatn", "700 30px Vazirmatn"].map((font) => document.fonts.load(font, "سلام ۱۲۳")));
	const canvas = document.createElement("canvas");
	canvas.width = W;
	canvas.height = H;
	const ctx = canvas.getContext("2d");
	if (!ctx) throw new Error("canvas");
	const text = (value: string, x: number, y: number, size: number, options: { color?: string; bold?: boolean; align?: CanvasTextAlign } = {}) => {
		ctx.font = `${options.bold ? 700 : 400} ${size}px Vazirmatn`;
		ctx.fillStyle = options.color ?? INK.strong;
		ctx.textAlign = options.align ?? "center";
		ctx.fillText(value, x, y);
	};
	ctx.direction = "rtl";
	ctx.textBaseline = "alphabetic";
	ctx.fillStyle = INK.paper;
	ctx.fillRect(0, 0, W, H);
	text(words.title, W / 2, 90, 52, { bold: true });

	// The legend, oldest day first, in the order of the bars.
	const slot = 270;
	rows.forEach((row, index) => {
		const x = W / 2 + (index - (rows.length - 1) / 2) * slot;
		ctx.fillStyle = SERIES[index]!;
		ctx.beginPath();
		ctx.roundRect(x - 105, 143, 30, 30, 6);
		ctx.fill();
		text(row.date.replace(/\d/g, (digit) => formatNumber(Number(digit))), x + 20, 169, 32);
	});

	const measures = measuresOf(rows);
	const lines = gridlines(Math.max(...measures.flatMap((size) => rows.map((row) => row[size] ?? 0))));
	const top = lines.at(-1)!;
	const y = (value: number) => PLOT.bottom - (value / top) * (PLOT.bottom - PLOT.top);
	for (const value of lines) {
		ctx.fillStyle = value === 0 ? INK.soft : INK.line;
		ctx.fillRect(PLOT.left, y(value) - 1, PLOT.right - PLOT.left, 2);
		text(formatNumber(value), PLOT.left - 22, y(value) + 9, 26, { color: INK.soft, align: "right" });
	}

	const group = (PLOT.right - PLOT.left) / measures.length;
	const step = Math.min((group - 28) / rows.length, 58);
	measures.forEach((size, at) => {
		const middle = PLOT.left + group * (at + 0.5);
		rows.forEach((row, index) => {
			const value = row[size];
			if (value === null) return;
			const x = middle + (index - rows.length / 2) * step;
			ctx.fillStyle = SERIES[index]!;
			ctx.beginPath();
			ctx.roundRect(x + 2, y(value), step - 4, PLOT.bottom - y(value), [7, 7, 0, 0]);
			ctx.fill();
			text(formatNumber(Math.round(value * 10) / 10), x + step / 2, y(value) - 12, step < 46 ? 19 : 23, { bold: true });
		});
		text(words.fields[size], middle, PLOT.bottom + 48, 32, { bold: true });
	});
	text(words.units, W / 2, H - 34, 26, { color: INK.soft });
	return new Promise((resolve, reject) => canvas.toBlob((blob) => (blob ? resolve(blob) : reject(new Error("canvas"))), "image/png"));
}
