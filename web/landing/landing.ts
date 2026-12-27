// The landing page's two live parts: the register anyone can try, and today's price and trial.
type Outcome = "present" | "excused" | "absent" | "cancelled";
type Session = { day: Date; outcome?: Outcome };

const PAID = 12; // sessions of the course
const MOST = 16; // tiles the register has room for
const LABELS: Record<Outcome, string> = { present: "حاضر", excused: "غیبت مجاز", absent: "غیبت غیرمجاز", cancelled: "لغو مربی" };
const number = new Intl.NumberFormat("fa-IR");
const weekday = new Intl.DateTimeFormat("fa-IR-u-ca-persian", { weekday: "long" });
const date = new Intl.DateTimeFormat("fa-IR-u-ca-persian", { day: "numeric", month: "long" });

const find = <T extends HTMLElement>(selector: string) => document.querySelector<T>(selector);
const board = find("[data-sessions]");
const left = find("[data-left]");
const said = find("[data-said]");

let sessions: Session[] = [];
let chosen = 0;

/** Saturdays, Mondays and Wednesdays, as in most gyms. */
function next(after: Date): Date {
	const day = new Date(after);
	do day.setDate(day.getDate() + 1); while (![6, 1, 3].includes(day.getDay()));
	return day;
}

const spends = (session: Session) => session.outcome === "present" || session.outcome === "absent";
const remaining = () => PAID - sessions.filter(spends).length;

/** As the panel does it: a session not spent comes back at the end of the course. */
function fit() {
	const kept = sessions.filter((session) => !session.outcome || spends(session)).length;
	for (let missing = PAID - kept; missing > 0; missing--) sessions.push({ day: next(sessions.at(-1)?.day ?? new Date()) });
	for (let extra = kept - PAID; extra > 0 && !sessions.at(-1)?.outcome; extra--) sessions.pop();
}

function reset() {
	const start = new Date();
	start.setDate(start.getDate() - 12);
	sessions = [{ day: next(start) }];
	fit();
	chosen = 0;
}

function draw(fresh = -1) {
	board?.replaceChildren(...sessions.map((session, index) => {
		const tile = document.createElement("button");
		tile.type = "button";
		tile.className = index === fresh ? "session fresh" : "session";
		tile.setAttribute("aria-pressed", String(index === chosen));
		if (session.outcome) tile.dataset.is = session.outcome;
		const [name, when, state] = [document.createElement("small"), document.createElement("small"), document.createElement("em")];
		name.textContent = weekday.format(session.day);
		when.textContent = date.format(session.day);
		state.textContent = session.outcome ? LABELS[session.outcome] : "";
		tile.append(name, when, state);
		tile.addEventListener("click", () => { chosen = index; draw(); board.querySelectorAll<HTMLElement>(".session")[index]?.focus(); });
		return tile;
	}));
	if (left) left.textContent = number.format(remaining());
}

function tell(outcome: Outcome, day: Date): string {
	const last = sessions.at(-1)?.day ?? day;
	const rest = `${number.format(remaining())} جلسه مانده`;
	if (remaining() === 0) return "دوره تمام شد. پنل برای تمدید به تو یادآوری می‌کند.";
	if (outcome === "present") return `حاضری ${date.format(day)} ثبت شد و ${rest}.`;
	if (outcome === "absent") return `این جلسه حساب شد و ${rest}.`;
	return `این جلسه کم نشد و به آخر دوره رفت: ${weekday.format(last)} ${date.format(last)}.`;
}

function stamp(outcome: Outcome) {
	const index = chosen;
	const session = sessions[index];
	if (!session) return;
	const isExtra = outcome === "excused" || outcome === "cancelled";
	if (isExtra && (!session.outcome || spends(session)) && sessions.length >= MOST) {
		if (said) said.textContent = "در این نمونه جای بیشتری نیست؛ «از اول» را بزن. پنل خودت چنین سقفی ندارد.";
		return;
	}
	session.outcome = outcome;
	fit();
	const waiting = sessions.findIndex((row) => !row.outcome);
	chosen = waiting === -1 ? index : waiting;
	draw(index);
	if (said) said.textContent = tell(outcome, session.day);
}

for (const button of document.querySelectorAll<HTMLButtonElement>("[data-stamp]")) button.addEventListener("click", () => { stopOpening(); stamp(button.dataset.stamp as Outcome); });
find("[data-again]")?.addEventListener("click", () => { stopOpening(); reset(); draw(); if (said) said.textContent = "یک جلسه را انتخاب کن و نتیجه‌اش را بزن."; });
board?.addEventListener("click", stopOpening, { capture: true });

// It opens with a few sessions already stamped, one after another; a touch takes over at once.
const opening: Outcome[] = ["present", "present", "excused", "present", "present"];
let timer = 0;
function stopOpening() { window.clearInterval(timer); }
reset();
if (matchMedia("(prefers-reduced-motion: reduce)").matches) {
	for (const outcome of opening) stamp(outcome);
} else {
	draw();
	timer = window.setInterval(() => {
		const outcome = opening.shift();
		if (outcome) stamp(outcome);
		else stopOpening();
	}, 420);
}

type Offer = { open: boolean; trial_days: number; support: string; plans: { price: number; days: number; athletes: number | null }[] };
const write = (selector: string, text: string) => { for (const place of document.querySelectorAll(selector)) place.textContent = text; };

/** What the page says of the price is what the panel sells today; without an answer the page's own words stay. */
async function offer() {
	const answer = await fetch("/api/start");
	if (!answer.ok) return;
	const { open, trial_days, support, plans } = (await answer.json()) as Offer;
	write("[data-trial]", number.format(trial_days));
	const plan = plans[0];
	if (plan) {
		write("[data-price]", number.format(plan.price));
		write("[data-days]", plan.days === 30 ? "هر ماه" : `برای ${number.format(plan.days)} روز`);
		write("[data-limit]", plan.athletes === null ? "تعداد ورزشکار سقف ندارد." : `تا ${number.format(plan.athletes)} ورزشکار با دورهٔ فعال.`);
	}
	if (!open) for (const link of document.querySelectorAll<HTMLAnchorElement>("[data-start]")) link.href = "/start?ask=true";
	const line = find("[data-support]");
	if (line && support) { line.textContent = `پشتیبانی: \u2068${support}\u2069`; line.hidden = false; }
}
offer().catch(() => undefined);
