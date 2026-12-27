import type { ComponentType, SVGProps } from "react";
import CameraIcon from "~icons/solar/camera-linear";
import GlobeIcon from "~icons/solar/global-linear";
import PhoneIcon from "~icons/solar/phone-calling-linear";
import LetterIcon from "~icons/solar/letter-linear";
import ChatIcon from "~icons/solar/chat-round-dots-linear";
import WhatsAppIcon from "~icons/solar/chat-round-linear";
import CaseIcon from "~icons/solar/case-linear";
import LinkIcon from "~icons/solar/link-linear";
import PinIcon from "~icons/solar/map-point-linear";
import PlayIcon from "~icons/solar/play-circle-linear";
import PlainIcon from "~icons/solar/plain-linear";
import { useQuery } from "@tanstack/react-query";
import { BannerSlider } from "@/features/banners/BannerSlider";
import { loginConfigQuery } from "@/features/auth/api";
import { slidesQuery } from "@/features/banners/api";
import { t } from "@/strings";
import { type ContactKind, logoUrl } from "./api";
import { ProductMark } from "./ProductMark";
import { useBrand } from "./useBrand";

const ICONS: Record<ContactKind, ComponentType<SVGProps<SVGSVGElement>>> = { website: GlobeIcon, instagram: CameraIcon, telegram: PlainIcon, bale: ChatIcon, phone: PhoneIcon, email: LetterIcon, whatsapp: WhatsAppIcon, eitaa: ChatIcon, rubika: ChatIcon, youtube: PlayIcon, aparat: PlayIcon, linkedin: CaseIcon, address: PinIcon, other: LinkIcon };

/** The coach's side of the login page: a band on a phone, a full-height poster beside the form on a desktop. */
export function LoginPoster() {
	const brand = useBrand();
	// Where no athlete trains, the poster speaks to coaches.
	const says = useQuery(loginConfigQuery).data?.only_platform ? { title: t.finder.poster, text: t.finder.posterText } : { title: t.login.posterTitle, text: t.login.posterText };
	const slides = useQuery(slidesQuery("LOGIN")).data ?? [];
	if (slides.length) {
		return (
			<div className="relative isolate flex min-h-72 flex-col justify-between gap-6 overflow-hidden bg-black px-6 py-8 text-white lg:min-h-dvh lg:p-12">
				<BannerSlider slides={slides} place="LOGIN" />
				<PosterMark onAccent={false} />
				<Contacts className="hidden lg:block" />
			</div>
		);
	}
	return (
		<div className="relative isolate flex flex-col justify-between gap-6 overflow-hidden bg-accent px-6 py-8 text-accent-foreground lg:min-h-dvh lg:p-12">
			<ProductMark className="absolute -bottom-6 -end-10 -z-10 h-28 opacity-10 lg:-bottom-10 lg:-end-20 lg:h-72" />
			<PosterMark onAccent />
			<div className="flex flex-col gap-2 lg:max-w-sm lg:gap-5">
				<p className="max-w-56 text-xl font-black leading-snug lg:max-w-none lg:text-5xl lg:leading-tight">{brand.login_title || says.title.map((line) => <span key={line} className="lg:block">{line} </span>)}</p>
				<p className="hidden text-lg leading-relaxed lg:block">{brand.login_text || (brand.login_title ? null : says.text)}</p>
			</div>
			<Contacts className="hidden lg:block" />
		</div>
	);
}

/** The gym's logo or name, and its slogan. An uploaded logo is drawn for a dark ground, so on the accent it gets one. */
function PosterMark({ onAccent }: { onAccent: boolean }) {
	const brand = useBrand();
	return (
		<div className="flex flex-col items-start gap-2 lg:gap-3">
			{brand.wide ? (
				<span className={onAccent ? "rounded-2xl bg-black px-4 py-3" : ""}><img src={logoUrl("wide", brand)} alt={brand.name} className="h-9 w-auto max-w-56 object-contain lg:h-14 lg:max-w-xs" /></span>
			) : (
				<span className="flex items-center gap-3">
					<ProductMark className="h-6 lg:h-9" />
					<span className="text-2xl font-black lg:text-4xl">{brand.name}</span>
				</span>
			)}
			{brand.slogan ? <p className="text-sm font-medium lg:text-lg">{brand.slogan}</p> : null}
		</div>
	);
}

/** Where to find the coach, for someone who has no account yet. */
export function Contacts({ className }: { className?: string }) {
	const { contacts } = useBrand();
	if (contacts.length === 0) return null;
	return (
		<nav aria-label={t.contacts.label} className={className}>
			<ul className="flex flex-wrap items-center justify-center gap-x-5 gap-y-1 lg:justify-start lg:gap-x-7">
				{contacts.map((link) => {
					const Icon = ICONS[link.kind] ?? LinkIcon;
					return (
						<li key={`${link.kind} ${link.label}`}>
							{link.url ? <a href={link.url} {...(link.url.startsWith("http") ? { target: "_blank", rel: "noopener" } : {})} className="inline-flex min-h-11 items-center gap-2 rounded-field text-sm font-medium underline-offset-4 outline-none hover:underline focus-visible:ring-2 focus-visible:ring-current">
								<Icon className="size-5" aria-hidden />
								{link.title}
							</a> : <span className="inline-flex min-h-11 items-center gap-2 text-sm"><Icon className="size-5 shrink-0" aria-hidden />{link.label}</span>}
						</li>
					);
				})}
			</ul>
		</nav>
	);
}
