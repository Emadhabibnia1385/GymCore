import type { ComponentType, SVGProps } from "react";
import CameraIcon from "~icons/solar/camera-linear";
import GlobeIcon from "~icons/solar/global-linear";
import PhoneIcon from "~icons/solar/phone-calling-linear";
import PlainIcon from "~icons/solar/plain-linear";
import { useQuery } from "@tanstack/react-query";
import { BannerSlider } from "@/features/banners/BannerSlider";
import { slidesQuery } from "@/features/banners/api";
import { t } from "@/strings";
import { SarmadIcon } from "./SarmadIcon";
import { SarmadWordmark } from "./SarmadWordmark";

const ICONS: Record<string, ComponentType<SVGProps<SVGSVGElement>>> = { website: GlobeIcon, instagram: CameraIcon, telegram: PlainIcon, phone: PhoneIcon };

/** The coach's side of the login page: a band on a phone, a full-height poster beside the form on a desktop. */
export function LoginPoster() {
	const slides = useQuery(slidesQuery("LOGIN")).data ?? [];
	if (slides.length) {
		return (
			<div className="relative isolate flex min-h-72 flex-col justify-between gap-6 overflow-hidden bg-black px-6 py-8 text-white lg:min-h-dvh lg:p-12">
				<BannerSlider slides={slides} place="LOGIN" />
				<SarmadWordmark size="poster" name={t.contacts.brand} />
				<Contacts className="hidden lg:block" />
			</div>
		);
	}
	return (
		<div className="relative isolate flex flex-col justify-between gap-6 overflow-hidden bg-accent px-6 py-8 text-accent-foreground lg:min-h-dvh lg:p-12">
			<SarmadIcon className="absolute -bottom-6 -end-6 -z-10 size-32 opacity-15 lg:-bottom-12 lg:-end-12 lg:size-80 xl:size-96" />
			{/* Drawn, not the uploaded logo: that one is lime and would vanish on the lime poster. */}
			<SarmadWordmark size="poster" tone="onAccent" name={t.contacts.brand} />
			<div className="flex flex-col gap-2 lg:max-w-sm lg:gap-5">
				<p className="max-w-56 text-xl font-black leading-snug lg:max-w-none lg:text-5xl lg:leading-tight">{t.login.posterTitle.map((line) => <span key={line} className="lg:block">{line} </span>)}</p>
				<p className="hidden text-lg leading-relaxed lg:block">{t.login.posterText}</p>
			</div>
			<Contacts className="hidden lg:block" />
		</div>
	);
}

/** Where to find the coach, for someone who has no account yet. */
export function Contacts({ className }: { className?: string }) {
	return (
		<nav aria-label={t.contacts.label} className={className}>
			<ul className="flex flex-wrap items-center justify-center gap-x-5 gap-y-1 lg:justify-start lg:gap-x-7">
				{t.contacts.links.map((link) => {
					const Icon = ICONS[link.key];
					return (
						<li key={link.key}>
							<a href={link.href} {...(link.href.startsWith("http") ? { target: "_blank", rel: "noopener" } : {})} className="inline-flex min-h-11 items-center gap-2 rounded-field text-sm font-medium underline-offset-4 outline-none hover:underline focus-visible:ring-2 focus-visible:ring-current">
								{Icon ? <Icon className="size-5" aria-hidden /> : null}
								{link.label}
							</a>
						</li>
					);
				})}
			</ul>
		</nav>
	);
}
