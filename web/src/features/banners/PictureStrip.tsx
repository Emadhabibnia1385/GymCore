import { useQuery } from "@tanstack/react-query";
import { useRef } from "react";
import ArrowIcon from "~icons/solar/alt-arrow-left-linear";
import { t } from "@/strings";
import { type Slide, slideImage, slidesQuery } from "./api";
import { SlideLink } from "./SlideLink";

const b = t.banners;
const arrow = "hidden size-10 cursor-pointer items-center justify-center rounded-full border border-border bg-surface outline-none hover:border-accent focus-visible:ring-2 focus-visible:ring-accent sm:flex";

/** The coach's own designed pictures in a row, whole and never cropped: their words are part of them. */
export function PictureStrip() {
	const slides = useQuery(slidesQuery("ORDER")).data ?? [];
	const track = useRef<HTMLUListElement>(null);
	if (slides.length === 0) return null;
	// Right to left: onward is towards the left edge.
	const go = (by: 1 | -1) => track.current?.scrollBy({ left: -by * track.current.clientWidth * 0.8, behavior: "smooth" });
	return (
		<section aria-label={b.region} className="flex flex-col gap-3">
			<ul ref={track} className="-mx-4 flex snap-x scroll-px-4 gap-3 overflow-x-auto px-4 [scrollbar-width:none] sm:mx-0 sm:scroll-px-0 sm:px-0">
				{slides.map((slide) => <li key={slide.id} className="w-[88%] max-w-96 shrink-0 snap-start sm:w-96"><Picture slide={slide} /></li>)}
			</ul>
			{slides.length > 2 ? (
				<div className="flex gap-2 self-end">
					<button type="button" className={arrow} aria-label={b.previous} onClick={() => go(-1)}><ArrowIcon className="size-5 rotate-180" aria-hidden /></button>
					<button type="button" className={arrow} aria-label={b.next} onClick={() => go(1)}><ArrowIcon className="size-5" aria-hidden /></button>
				</div>
			) : null}
		</section>
	);
}

function Picture({ slide }: { slide: Slide }) {
	const src = slideImage(slide);
	const box = "block aspect-[3/2] w-full overflow-hidden rounded-2xl border border-border";
	const body = src ? (
		<img src={src} alt={slide.text ? `${slide.title}: ${slide.text}` : slide.title} className="size-full bg-black object-contain" />
	) : (
		<span className="flex size-full flex-col justify-end gap-1 bg-accent p-5 text-accent-foreground"><span className="text-xl font-black">{slide.title}</span><span className="text-sm">{slide.text}</span></span>
	);
	return slide.link ? <SlideLink link={slide.link} className={`${box} outline-none hover:border-accent focus-visible:ring-2 focus-visible:ring-accent`}>{body}</SlideLink> : <div className={box}>{body}</div>;
}
