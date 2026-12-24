// Draws the athletes a person can pick instead of a photo, into web/public/avatars (male-5…20, female-5…20;
// 1…4 are GymCore's own drawings). The faces are Pablo Stanley's Avataaars (free for personal and
// commercial use, avataaars.com) through DiceBear (MIT); the sport things on top are ours.
//
//   npm i --prefix <dir> @dicebear/core@9.4.3 @dicebear/avataaars@9.4.3
//   node scripts/avatars/make.mjs <dir>
import fs from "node:fs";
import { createRequire } from "node:module";
import { pathToFileURL } from "node:url";

const from = createRequire(pathToFileURL(`${process.argv[2]}/`));
const load = (name) => import(pathToFileURL(from.resolve(name)));
const { createAvatar } = await load("@dicebear/core");
const style = await load("@dicebear/avataaars");
const out = new URL("../../web/public/avatars/", import.meta.url);

const LIME = "b2f828", BLACK = "14170f", GREY = "39402c", WHITE = "f4f7ec";
const BACK = { lime: ["#c6ff4a", "#7db80f"], dark: ["#39432a", "#12160b"], olive: ["#7f9f35", "#33430f"], mint: ["#e2fbab", "#a3d63a"] };
const SKIN = { light: "ffdbb4", fair: "edb98a", tan: "d08b5b", brown: "ae5d29" };
const HAIR = { black: "2c1b18", brown: "4a312c", chestnut: "724133", auburn: "a55728", gold: "b58143" };

const props = {
	towel: `<path d="M92 214c-9 16-12 38-12 70h27c0-26 1-44 7-57ZM188 214c9 16 12 38 12 70h-27c0-26-1-44-7-57Z" fill="#f4f7ec"/><path d="M80 262h27M173 262h27M81 253h26M173 253h26" stroke="#7db80f" stroke-width="4"/>`,
	phones: `<path d="M76 122C70 20 210 20 204 122" fill="none" stroke="#14170f" stroke-width="10"/><rect x="64" y="104" width="21" height="42" rx="10" fill="#b2f828" stroke="#14170f" stroke-width="4"/><rect x="195" y="104" width="21" height="42" rx="10" fill="#b2f828" stroke="#14170f" stroke-width="4"/>`,
	medal: `<path d="M108 206l27 45M172 206l-27 45" stroke="#7db80f" stroke-width="8"/><circle cx="140" cy="258" r="15" fill="#f2c230" stroke="#b98a10" stroke-width="3"/><path d="M140 249l2.700 6 6.300.6-4.800 4.200 1.500 6.200-5.700-3.300-5.700 3.300 1.500-6.200-4.800-4.200 6.300-.6Z" fill="#fff6d0"/>`,
	bell: `<g transform="translate(140 254)" stroke="#14170f" stroke-width="2"><rect x="-22" y="-4" width="44" height="8" fill="#f4f7ec"/><rect x="-32" y="-13" width="9" height="26" rx="3" fill="#39402c"/><rect x="23" y="-13" width="9" height="26" rx="3" fill="#39402c"/></g>`,
};

// top, hair colour, skin, clothes, clothes colour, background, thing, beard, glasses
const male = [
	["shortFlat", "black", "fair", "hoodie", BLACK, "lime"],
	["theCaesar", "black", "tan", "shirtCrewNeck", LIME, "dark", "towel", "beardLight"],
	["shortCurly", "brown", "light", "shirtVNeck", BLACK, "mint", "phones"],
	["shortRound", "chestnut", "fair", "shirtScoopNeck", GREY, "olive", "medal", "beardMedium"],
	["shortWaved", "black", "fair", "shirtCrewNeck", BLACK, "lime", "towel"],
	["dreads01", "black", "brown", "hoodie", LIME, "dark"],
	["shaggy", "brown", "fair", "shirtScoopNeck", BLACK, "olive", "phones"],
	["shortRound", "black", "tan", "shirtVNeck", GREY, "mint", "bell", "beardLight"],
	["theCaesarAndSidePart", "black", "light", "hoodie", GREY, "lime", null, "beardMedium"],
	["frizzle", "chestnut", "light", "shirtCrewNeck", LIME, "dark", "medal"],
	["shortFlat", "brown", "tan", "shirtScoopNeck", BLACK, "olive", "towel", "beardMedium", "prescription02"],
	["shortWaved", "gold", "light", "hoodie", BLACK, "mint"],
	["hat", "black", "fair", "shirtCrewNeck", BLACK, "olive", null, "beardLight"],
	["winterHat02", "black", "tan", "hoodie", GREY, "dark", null, "beardMedium"],
	["shortFlat", "black", "brown", "shirtVNeck", LIME, "olive", "phones"],
	["theCaesar", "chestnut", "fair", "shirtCrewNeck", WHITE, "dark", "bell", null, "round"],
];
const female = [
	["miaWallace", "chestnut", "fair", "hoodie", BLACK, "lime"],
	["straight01", "brown", "light", "shirtCrewNeck", LIME, "dark", "towel"],
	["curly", "black", "tan", "shirtCrewNeck", BLACK, "mint", "phones"],
	["bob", "chestnut", "fair", "hoodie", GREY, "olive"],
	["longButNotTooLong", "black", "light", "shirtCrewNeck", BLACK, "lime", "medal"],
	["froBand", "black", "brown", "hoodie", LIME, "dark"],
	["straight02", "auburn", "light", "shirtCrewNeck", GREY, "mint", "towel"],
	["straight02", "black", "tan", "shirtCrewNeck", LIME, "olive", "phones"],
	["bob", "black", "fair", "hoodie", BLACK, "lime"],
	["miaWallace", "black", "light", "shirtCrewNeck", LIME, "dark", "bell"],
	["straightAndStrand", "gold", "light", "shirtCrewNeck", BLACK, "olive", "phones"],
	["longButNotTooLong", "chestnut", "tan", "hoodie", GREY, "mint"],
	["hijab", "black", "fair", "hoodie", BLACK, "lime", null, null, null, BLACK],
	["hijab", "black", "light", "shirtCrewNeck", BLACK, "dark", "medal", null, null, LIME],
	["hijab", "black", "tan", "hoodie", GREY, "olive", null, null, null, WHITE],
	["hijab", "black", "fair", "shirtCrewNeck", LIME, "mint", "phones", null, "prescription02", GREY],
];

const MOUTH = ["smile", "twinkle", "default"];
function draw(kind, [top, hair, skin, clothing, clothes, back, thing, beard, glasses, hat = LIME], i) {
	const svg = createAvatar(style, {
		seed: "athlete", top: [top], topProbability: 100, hairColor: [HAIR[hair]], hatColor: [hat], skinColor: [SKIN[skin]],
		clothing: [clothing], clothesColor: [clothes], eyes: [i % 4 === 1 ? "happy" : "default"], eyebrows: ["defaultNatural"], mouth: [MOUTH[i % 3]],
		facialHair: beard ? [beard] : [], facialHairProbability: beard ? 100 : 0, facialHairColor: [HAIR[hair]],
		accessories: glasses ? [glasses] : [], accessoriesProbability: glasses ? 100 : 0, accessoriesColor: [BLACK],
	}).toString();
	const [a, b] = BACK[back];
	const ground = `<defs><linearGradient id="gc" x2="0" y2="1"><stop stop-color="${a}"/><stop offset="1" stop-color="${b}"/></linearGradient></defs><rect width="280" height="280" fill="url(#gc)"/>`;
	const done = svg.replace(/<metadata[\s\S]*?<\/metadata>/, "").replace(/^(<svg[^>]*>)/, `$1${ground}`).replace(/<\/svg>\s*$/, `${props[thing] ?? ""}</svg>\n`);
	fs.writeFileSync(new URL(`${kind}-${i + 5}.svg`, out), done);
}
male.forEach((row, i) => draw("male", row, i));
female.forEach((row, i) => draw("female", row, i));
