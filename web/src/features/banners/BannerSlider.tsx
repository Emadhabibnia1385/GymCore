import { tv } from "tailwind-variants";
import PauseIcon from "~icons/solar/pause-bold";
import PlayIcon from "~icons/solar/play-bold";
import { ProductMark } from "@/features/brand/ProductMark";
import { useBrand } from "@/features/brand/useBrand";
import { fill, t } from "@/strings";
import { type Place, type Slide, slideImage } from "./api";
import { SlideLink } from "./SlideLink";
import { useSlider } from "./useSlider";

const b = t.banners;
const styles = tv({
	slots: {
		root: "group relative isolate overflow-hidden",
		track: "flex size-full snap-x snap-mandatory overflow-x-auto overscroll-x-contain [scrollbar-width:none]",
		// Every picture keeps its lower third empty for the words, so a crop takes from there, not from a face.
		image: "absolute inset-0 -z-20 size-full object-cover",
		shade: "absolute inset-0 -z-10",
		slide: "relative isolate flex size-full shrink-0 snap-start snap-always flex-col justify-end overflow-hidden",
		body: "relative flex flex-col items-start",
		title: "text-balance font-black leading-tight",
		text: "leading-relaxed opacity-90",
		action: "mt-1 inline-flex min-h-11 items-center rounded-full px-5 text-sm font-bold outline-none transition-transform hover:scale-105 focus-visible:ring-2 focus-visible:ring-current focus-visible:ring-offset-2",
		controls: "absolute bottom-3 end-3 flex items-center rounded-full bg-black/45 px-1 text-white backdrop-blur-sm",
		control: "flex size-7 cursor-pointer items-center justify-center rounded-full outline-none focus-visible:ring-2 focus-visible:ring-white",
	},
	variants: {
		// The page decides the box: a wide card on the first page, the whole side of the sign-in page.
		place: {
			HOME: { image: "object-top", shade: "bg-linear-to-l from-black/85 via-black/35 to-transparent", root: "aspect-video rounded-3xl border border-border sm:aspect-[5/2] lg:aspect-auto lg:h-full lg:min-h-80", body: "max-w-xl gap-1.5 p-5 pb-12 lg:p-8 lg:pb-12", title: "text-xl lg:text-3xl", text: "line-clamp-2 text-sm lg:text-base" },
			// A designed picture with its words: the box has the picture's own shape, and only its rounded edge is trimmed.
			ORDER: { image: "scale-[1.02]", shade: "hidden", root: "aspect-3/2 rounded-3xl border border-border", body: "gap-1.5 p-5 pb-12", title: "text-xl lg:text-3xl", text: "text-sm lg:text-base" },
			LOGIN: { image: "object-[50%_20%]", shade: "bg-linear-to-t from-black/90 via-black/40 to-black/10", root: "absolute inset-0 -z-10", body: "gap-2 px-6 pb-14 lg:max-w-xl lg:gap-4 lg:px-12 lg:pb-32", title: "text-xl lg:text-5xl", text: "hidden text-lg lg:block" },
		},
		picture: {
			true: { slide: "bg-black text-white", action: "bg-accent text-accent-foreground" },
			false: { slide: "bg-accent text-accent-foreground", action: "bg-accent-foreground text-accent" },
		},
	},
});

/** The coach's slides. Moves by itself and by hand; one slide has no controls. */
export function BannerSlider({ slides, place }: { slides: Slide[]; place: Place }) {
	const { track, index, goTo, onScroll, playing, setPlaying, setHeld } = useSlider(slides.length);
	const css = styles({ place });
	// A slide may point at a page the coach has taken out of the students' panel since: then it only shows.
	const { hidden } = useBrand();
	const shown = slides.map((slide) => (hidden.some((section) => slide.link?.startsWith(`/${section}`)) ? { ...slide, link: null } : slide));
	const Toggle = playing ? PauseIcon : PlayIcon;
	return (
		<section aria-label={b.region} className={css.root()} onPointerEnter={() => setHeld(true)} onPointerLeave={() => setHeld(false)} onFocus={() => setHeld(true)} onBlur={() => setHeld(false)}>
			<ul ref={track} className={css.track()} onScroll={onScroll}>
				{shown.map((slide, at) => <Card key={slide.id} slide={slide} place={place} hidden={at !== index} eager={at === 0} />)}
			</ul>
			{slides.length > 1 ? (
				<div className={css.controls()}>
					{slides.map((slide, at) => (
						<button key={slide.id} type="button" className={css.control()} aria-label={fill(b.goTo, { n: at + 1, name: slide.title })} aria-current={at === index} onClick={() => goTo(at)}>
							<span className={at === index ? "h-2 w-5 rounded-full bg-accent" : "size-2 rounded-full bg-white/60"} />
						</button>
					))}
					<button type="button" className={css.control()} aria-label={playing ? b.pause : b.play} onClick={() => setPlaying(!playing)}><Toggle className="size-3.5" aria-hidden /></button>
				</div>
			) : null}
		</section>
	);
}

function Card({ slide, place, hidden, eager }: { slide: Slide; place: Place; hidden: boolean; eager: boolean }) {
	const src = slideImage(slide);
	const css = styles({ place, picture: src !== null });
	if (place === "ORDER" && src) {
		const whole = <img src={src} alt={slide.text ? `${slide.title}: ${slide.text}` : slide.title} loading={eager ? "eager" : "lazy"} className={css.image()} />;
		return <li className={css.slide()} inert={hidden}>{slide.link ? <SlideLink link={slide.link} className="absolute inset-0 outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-accent">{whole}</SlideLink> : whole}</li>;
	}
	return (
		<li className={css.slide()} inert={hidden}>
			{src ? (
				<>
					<img src={src} alt="" loading={eager ? "eager" : "lazy"} className={css.image()} />
					<div className={css.shade()} />
				</>
			) : (
				<ProductMark className="absolute -bottom-6 -end-10 -z-10 h-32 opacity-10 lg:h-56" />
			)}
			<div className={css.body()}>
				<p className={css.title()}>{slide.title}</p>
				{slide.text ? <p className={css.text()}>{slide.text}</p> : null}
				{slide.link && slide.button ? <SlideLink link={slide.link} className={css.action()}>{slide.button}</SlideLink> : null}
			</div>
		</li>
	);
}
