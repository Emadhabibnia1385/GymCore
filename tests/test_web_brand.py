"""The panel's name, title and logos."""
# ruff: noqa: E501  (request bodies read best on one line)

import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.api.main import app
from app.core.config import get_settings
from app.models import Platform
from app.services import auth as auth_service
from app.services import branding, web_auth
from app.services import identities as identities_service
from app.services import persons as persons_service
from app.services import settings as settings_service


@pytest.fixture()
def coach(db, monkeypatch, tmp_path):
    monkeypatch.setattr(get_settings(), "web_cookie_secure", False)
    monkeypatch.setattr(get_settings(), "upload_dir", tmp_path)
    api = TestClient(app)
    person = identities_service.get_or_create_person(db, Platform.TELEGRAM, "111", "مربی")
    auth_service.sync_owner_role(db, Platform.TELEGRAM, "111", person)
    api.cookies.set("gc_session", web_auth.start_session(db, person, "111"))
    return api


def _png(width=300, height=100, color=(178, 248, 40, 255), fmt="PNG"):
    buffer = io.BytesIO()
    Image.new("RGBA" if fmt == "PNG" else "RGB", (width, height), color[: 4 if fmt == "PNG" else 3]).save(buffer, fmt)
    return buffer.getvalue()


def _upload(api, kind, content, name="logo.png"):
    return api.post(f"/api/admin/brand/logo/{kind}", files={"file": (name, content, "application/octet-stream")})


def test_the_defaults_are_english(db, coach):
    brand = TestClient(app).get("/api/brand").json()  # public: no sign-in
    assert (brand["name"], brand["title"]) == ("GymCore", "GymCore")
    assert brand["wide"] is False and brand["icon"] is False


def test_only_the_coach_can_change_the_brand(db, monkeypatch, tmp_path):
    monkeypatch.setattr(get_settings(), "web_cookie_secure", False)
    monkeypatch.setattr(get_settings(), "upload_dir", tmp_path)
    student = persons_service.create(db, name="سارا")
    identities_service.link_identity(db, student.id, Platform.TELEGRAM, "5001")
    api = TestClient(app)
    assert api.put("/api/admin/brand", json={"name": "x"}).status_code == 401
    api.cookies.set("gc_session", web_auth.start_session(db, student, "5001"))
    assert api.put("/api/admin/brand", json={"name": "x"}).status_code == 403
    assert _upload(api, "wide", _png()).status_code == 403
    assert api.delete("/api/admin/brand/logo/wide").status_code == 403


def test_the_name_and_title_are_set_and_validated(db, coach):
    ok = coach.put("/api/admin/brand", json={"name": "  Iron   Gym ", "title": "Iron Gym — پنل"})
    assert ok.json()["name"] == "Iron Gym" and ok.json()["title"] == "Iron Gym — پنل"
    assert coach.put("/api/admin/brand", json={"name": "Iron", "title": ""}).json()["title"] == "Iron"
    assert coach.put("/api/admin/brand", json={"name": "  ", "title": "x"}).status_code == 422
    assert coach.put("/api/admin/brand", json={"name": "x" * 61}).status_code == 422
    assert TestClient(app).get("/api/brand").json()["name"] == "Iron"


def test_a_wide_logo_is_stored_resized_and_served_to_everyone(db, coach):
    res = _upload(coach, "wide", _png(2000, 400))
    assert res.status_code == 200 and res.json()["wide"] is True and res.json()["version"] == 1
    served = TestClient(app).get("/api/brand/logo/wide")
    assert served.status_code == 200 and served.headers["content-type"] == "image/png"
    assert Image.open(io.BytesIO(served.content)).size == (800, 160)  # fitted, never cropped
    assert TestClient(app).get("/api/brand/logo/icon").status_code == 404  # no such kind


def test_an_icon_becomes_every_size_the_install_needs(db, coach):
    assert _upload(coach, "icon", _png(900, 300)).status_code == 200
    anon = TestClient(app)
    for size, side in (("512", 512), ("192", 192), ("180", 180), ("maskable", 512)):
        image = Image.open(io.BytesIO(anon.get(f"/api/brand/icon/{size}").content))
        assert image.size == (side, side)
    maskable = Image.open(io.BytesIO(anon.get("/api/brand/icon/maskable").content))
    assert maskable.getpixel((0, 0))[3] == 255  # opaque corners: safe inside any mask
    assert anon.get("/api/brand/icon/999").status_code == 404


def test_the_manifest_follows_the_brand(db, coach):
    anon = TestClient(app)
    first = anon.get("/api/brand/manifest.webmanifest").json()
    assert first["name"] == "GymCore" and first["icons"][0]["src"] == "/icons/icon-192.png"
    coach.put("/api/admin/brand", json={"name": "Iron", "title": "Iron Gym"})
    _upload(coach, "icon", _png(600, 600))
    again = anon.get("/api/brand/manifest.webmanifest")
    assert again.headers["content-type"].startswith("application/manifest+json")
    body = again.json()
    assert (body["name"], body["short_name"]) == ("Iron Gym", "Iron")
    assert [i["src"] for i in body["icons"]][0].startswith("/api/brand/icon/192?v=")
    assert any(i.get("purpose") == "maskable" for i in body["icons"])


def test_a_logo_can_be_removed_and_the_version_moves_on(db, coach):
    _upload(coach, "wide", _png())
    gone = coach.delete("/api/admin/brand/logo/wide").json()
    assert gone["wide"] is False and gone["version"] == 2
    assert TestClient(app).get("/api/brand/logo/wide").status_code == 404
    assert coach.delete("/api/admin/brand/logo/nope").status_code == 422


def test_a_file_that_is_not_a_safe_image_is_refused(db, coach):
    assert _upload(coach, "wide", b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>", "x.svg").status_code == 422
    assert _upload(coach, "wide", b"not an image at all").status_code == 422
    assert _upload(coach, "wide", b"\x89PNG\r\n\x1a\n" + b"\x00" * 50).status_code == 422  # a header and nothing else
    gif = io.BytesIO()
    Image.new("P", (10, 10)).save(gif, "GIF")
    assert _upload(coach, "wide", gif.getvalue(), "x.gif").status_code == 422  # not an allowed format
    assert _upload(coach, "wide", _png(5000, 10)).status_code == 422  # too large a side
    assert _upload(coach, "wide", b"\x00" * (5 * 1024 * 1024 + 10)).status_code == 422
    assert _upload(coach, "banana", _png()).status_code == 422
    assert TestClient(app).get("/api/brand").json()["wide"] is False  # nothing was stored


def test_a_jpeg_is_accepted_and_stored_as_png(db, coach):
    assert _upload(coach, "wide", _png(400, 120, fmt="JPEG"), "photo.jpg").status_code == 200
    served = TestClient(app).get("/api/brand/logo/wide")
    assert served.content.startswith(b"\x89PNG")


def test_what_is_left_out_of_a_change_stays(coach):
    coach.put("/api/admin/brand", json={"name": "Iron", "title": "Iron"})
    changed = coach.put("/api/admin/brand", json={"accent": "#1D4ED8", "hidden": ["calories", "home", "payments"]}).json()
    assert (changed["name"], changed["accent"]) == ("Iron", "#1d4ed8")
    assert changed["hidden"] == ["payments", "calories"]  # only pages that may go, in the menu's order
    words = coach.put("/api/admin/brand", json={"login_title": " سلام ", "login_text": "بیا تو"}).json()
    assert (words["login_title"], words["login_text"], words["accent"]) == ("سلام", "بیا تو", "#1d4ed8")
    assert coach.put("/api/admin/brand", json={"accent": "#b2f828"}).json()["accent"] == ""  # the product's own


@pytest.mark.parametrize("accent", ["red", "#12", "#gggggg", "url(x)"])
def test_only_a_real_colour_is_taken(coach, accent):
    assert coach.put("/api/admin/brand", json={"accent": accent}).status_code == 422


def test_strangers_see_the_links_of_the_bots_until_the_coach_says_otherwise(db, coach):
    def shown():
        return {c["kind"]: (c["label"], c["url"]) for c in TestClient(app).get("/api/brand").json()["contacts"]}

    assert shown()["telegram"] == ("@nyxon_tech", "https://t.me/nyxon_tech")
    assert shown()["website"] == ("nyxon.tech", "https://nyxon.tech/")
    typed = [
        {"kind": kind, "value": value} for kind, value in (("telegram", "@iron_coach"), ("phone", "۰۹۱۲ ۰۰۰ ۰۰۰۰"),
        ("website", "iron.example"), ("email", "a@iron.example"), ("instagram", " "))
    ]
    assert coach.put("/api/admin/brand", json={"contacts": typed}).status_code == 200
    assert shown() == {
        "website": ("iron.example", "https://iron.example"), "telegram": ("@iron_coach", "https://t.me/iron_coach"),
        "phone": ("09120000000", "tel:09120000000"), "email": ("a@iron.example", "mailto:a@iron.example"),
    }
    for bad in ({"website": "javascript:alert(1)"}, {"email": "x"}, {"phone": "12"}, {"instagram": 'https://x"y'}):
        assert coach.put("/api/admin/brand", json={"contacts": [{"kind": kind, "value": value} for kind, value in bad.items()]}).status_code == 422, bad


def test_the_coach_lists_his_own_ways_in_his_own_order(db, coach):
    rows = [
        {"kind": "address", "title": "باشگاه", "value": "تهران، خیابان نمونه"}, {"kind": "phone", "title": "پذیرش", "value": "09120000000"},
        {"kind": "phone", "value": "02100000000"}, {"kind": "whatsapp", "value": "0912 000 0000"}, {"kind": "eitaa", "value": "@iron"},
    ]
    shown = coach.put("/api/admin/brand", json={"contacts": rows}).json()["contacts"]
    assert [(c["title"], c["label"], c["url"]) for c in shown] == [
        ("باشگاه", "تهران، خیابان نمونه", ""), ("پذیرش", "09120000000", "tel:09120000000"), ("تلفن", "02100000000", "tel:02100000000"),
        ("واتساپ", "+989120000000", "https://wa.me/989120000000"), ("ایتا", "@iron", "https://eitaa.com/iron"),
    ]
    again = [{"kind": c["kind"], "title": c["title"], "value": c["url"] or c["label"]} for c in shown]
    assert coach.put("/api/admin/brand", json={"contacts": again}).json()["contacts"] == shown
    assert coach.put("/api/admin/brand", json={"contacts": rows * 2}).status_code == 422
    assert coach.put("/api/admin/brand", json={"contacts": [{"kind": "fax", "value": "1"}]}).status_code == 422


def test_contacts_kept_the_first_way_still_show(db):
    settings_service.set_value(db, "public_contacts", '{"phone": "tel:09120000000", "website": "https://iron.example"}')
    assert [(c.kind, c.title, c.label) for c in branding.public_contacts(db)] == [
        ("website", "سایت", "iron.example"), ("phone", "تلفن", "09120000000"),
    ]


def test_the_coach_chooses_what_is_behind_a_pdf(db, coach):
    def put(**back):
        return coach.put("/api/admin/brand", json={"slogan": " قوی‌تر  از دیروز ", "back": back})

    def drawn():
        page = coach.get("/api/admin/brand/sample.pdf")
        assert page.content.startswith(b"%PDF")
        return page.content

    first = drawn()
    assert put(kind="text", text="").status_code == 422 and put(kind="image").status_code == 422
    assert put(kind="none", strength=9).status_code == 422
    kept = put(kind="text", text="آهن", strength=3).json()
    assert (kept["slogan"], kept["back"]) == ("قوی‌تر از دیروز", {"kind": "text", "text": "آهن", "strength": 3})
    assert len(drawn()) != len(first)
    assert _upload(coach, "pdf", _png(color=(10, 90, 200, 255))).json()["back_image"] is True
    assert put(kind="image", strength=1).status_code == 200 and drawn()
    assert coach.delete("/api/admin/brand/logo/pdf").json()["back"]["kind"] == "brand"
    assert put(kind="none").status_code == 200 and drawn()
    assert TestClient(app).get("/api/admin/brand/sample.pdf").status_code == 401


def test_a_dark_colour_is_lightened_until_it_reads_on_black():
    assert branding.on_black("") == (178, 248, 40)
    assert branding.on_black("#b2f828") == (178, 248, 40)
    assert min(branding.on_black("#00007f")) > 60


@pytest.mark.parametrize("logos", [[], ["wide", "icon"]])
def test_a_pdf_wears_the_brand(db, coach, logos):
    student = persons_service.create(db, name="سارا")
    coach.put("/api/admin/brand", json={"name": "باشگاه آهن", "accent": "#1d4ed8"})
    for kind in logos:
        assert _upload(coach, kind, _png(color=(255, 255, 255, 120))).status_code == 200
    form = {"gender": "FEMALE", "age": 30, "height_cm": 165, "weight": 60, "training": {"activity": 1.5, "change": 0, "protein": 2, "fat": 25}}
    plan = coach.post(f"/api/admin/students/{student.id}/nutrition", json=form).json()
    assert coach.get(f"/api/admin/nutrition/{plan['id']}/pdf").content.startswith(b"%PDF")
