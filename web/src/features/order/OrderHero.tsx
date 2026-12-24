import { BannerSlider, type Slide } from "@/features/banners";
import { t } from "@/strings";

/** The part of the page the button brings into view. */
export const START = "order-start";

/** The coach's pictures on one side; on the other his own words, which stay while the pictures change. */
export function OrderHero({ title, text, slides }: { title: string; text: string; slides: Slide[] }) {
	const start = () => document.getElementById(START)?.scrollIntoView({ behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
	return (
		<div className={slides.length ? "grid grid-cols-1 gap-4 lg:grid-cols-2" : ""}>
			{slides.length ? <BannerSlider slides={slides} place="ORDER" /> : null}
			<div className="flex flex-col items-start justify-center gap-3 rounded-3xl bg-accent p-6 text-accent-foreground lg:gap-4 lg:p-10">
				<h2 className="text-balance text-2xl font-black leading-tight lg:text-4xl">{title}</h2>
				<p className="max-w-md leading-relaxed lg:text-lg">{text}</p>
				<button type="button" onClick={start} className="mt-1 inline-flex min-h-11 cursor-pointer items-center rounded-full bg-accent-foreground px-6 font-bold text-accent outline-none transition-transform hover:scale-105 focus-visible:ring-2 focus-visible:ring-current focus-visible:ring-offset-2">{t.order.start}</button>
			</div>
		</div>
	);
}
