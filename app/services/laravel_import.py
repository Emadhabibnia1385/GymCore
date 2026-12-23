"""Bring the coach's old Laravel panel (gym.mahdisarmad.com) into GymCore.

Input: the phpMyAdmin dump, plus the folder of photos when there is one.

- A student is matched by mobile number (either of the two we keep). A match keeps
  everything GymCore already knows: only empty fields are filled. No match is a new student.
  `same` names the matches a phone cannot make: old student id → person id.
- Everything imported is remembered in `import_links`, so running again adds nothing twice
  and never brings back what the coach deleted since. A later run with more photos fills in
  the pictures that were missing.
- Nobody is messaged. The whole import is one transaction: it lands completely or not at all.
- What cannot be carried over is never guessed; it is listed in the report.
"""

from __future__ import annotations

import html
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time
from pathlib import Path

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.copy import import_texts as T
from app.core.exceptions import ValidationError
from app.core.jalali import parse_jalali
from app.core.phone import is_valid_phone, normalize_phone
from app.models import (
    BodyMeasurement,
    BodyPhoto,
    BodyProfile,
    Exercise,
    Gender,
    ImportLink,
    Person,
    PlanAssignment,
    PlanType,
    Role,
    StudentType,
    Workout,
    WorkoutItem,
    WorkoutSection,
    WorkoutSet,
)
from app.services import body as body_service
from app.services import exercises as exercises_service
from app.services import mysql_dump, pictures
from app.services import persons as persons_service
from app.services import workouts as workouts_service

SOURCE = "laravel"
_SET_COLUMNS = (("intensity", "ints"), ("sets", "sets"), ("reps", "reps"), ("weight", "wt"),
                ("tempo", "tempo"), ("rest", "rest"))
_SIZE_COLUMNS = {"weight": "weight", "chest": "chest", "waist": "waist", "abdomen": "abs",
                 "hip": "hip", "thigh": "thighs", "calf": "calves", "biceps": "biceps",
                 "wrist": "wrist"}
# The old form opened on today's date, so an untouched birthday is the day they signed up.
_YOUNGEST = 10

Row = mysql_dump.Row


@dataclass
class Report:
    counts: Counter = field(default_factory=Counter)
    issues: dict[str, list[str]] = field(default_factory=dict)

    def flag(self, title: str, detail: str) -> None:
        self.issues.setdefault(title, []).append(detail)

    def text(self) -> str:
        lines = [T.TITLE, ""]
        lines += [f"{label}: {self.counts[key]}" for key, label in T.COUNTS.items()]
        for title, details in self.issues.items():
            lines += ["", f"— {title} ({len(details)})", *(f"  • {d}" for d in details)]
        lines += ["", T.NOT_CARRIED]
        return "\n".join(lines)


# --- reading the old values ---


def _clean(raw: str | None, limit: int = 60) -> str | None:
    """Plain text: tags and entities out, «-» and blanks are nothing."""
    text = re.sub(r"<br\s*/?>|</p>|</li>", "\n", raw or "", flags=re.I)
    text = html.unescape(re.sub(r"<[^>]+>", "", text)).replace("\xa0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = "\n".join(line.strip() for line in text.splitlines() if line.strip())
    return None if text in ("", "-", "--", "0", "#N/A") else text[:limit]


def _number(raw: str | None, low: float, high: float) -> float | None:
    try:
        value = float((raw or "").replace(",", ".").strip())
    except ValueError:
        return None
    return round(value, 2) if low <= value <= high else None


def _short_date(raw: str | None) -> date | None:
    """`24-05-12`, a Gregorian date with a two-digit year."""
    match = re.fullmatch(r"(\d\d)-(\d\d)-(\d\d)", (raw or "").strip())
    if match is None:
        return None
    year, month, day = (int(p) for p in match.groups())
    try:
        return date(2000 + year if year < 50 else 1900 + year, month, day)
    except ValueError:
        return None


def _moment(raw: str | None) -> datetime | None:
    try:
        return datetime.fromisoformat(raw or "").replace(tzinfo=UTC)
    except ValueError:
        return None


def _live(tables: dict[str, list[Row]], name: str) -> list[Row]:
    return [row for row in tables.get(name, []) if not row.get("deleted_at")]


def _id(row: Row, column: str = "id") -> int:
    return int(row[column] or 0)


class _Import:
    def __init__(self, db: Session, tables: dict[str, list[Row]], photos: Path | None,
                 same: dict[int, int] | None = None) -> None:
        self.db, self.tables, self.report = db, tables, Report()
        self.same = same or {}
        self.links = {
            (link.kind, link.old_id): link.new_id
            for link in db.scalars(select(ImportLink).where(ImportLink.source == SOURCE))
        }
        self.photos = {p.name: p for p in photos.rglob("*") if p.is_file()} if photos else {}
        self.people: dict[int, Person] = {}
        self.exercises: dict[int, int] = {}
        self.pictures: dict[int, Path] = {}  # exercise id → the file to take
        self.new_files: list[Path] = []

    def link(self, kind: str, old_id: int, new_id: int) -> None:
        self.db.add(ImportLink(source=SOURCE, kind=kind, old_id=old_id, new_id=new_id))
        self.links[(kind, old_id)] = new_id

    def photo(self, address: str | None) -> Path | None:
        return self.photos.get((address or "").rsplit("/", 1)[-1])

    # --- students ---

    def students(self) -> None:
        for row in _live(self.tables, "users"):
            if row.get("hit") != "1":  # the coach's own logins
                self.report.counts["admins"] += 1
                continue
            person = self._student(row)
            if person is not None:
                self.people[_id(row)] = person
                self._profile(row, person)

    def _student(self, row: Row) -> Person | None:
        known = self.links.get(("person", _id(row)))
        if known is not None:
            return self.db.get(Person, known)  # None: deleted here since, and stays deleted
        name = " ".join(f"{row['first_name'] or ''} {row['last_name'] or ''}".split())[:150]
        if _id(row) in self.same:
            person = persons_service.get(self.db, self.same[_id(row)])
            return self._matched(row, name, person)
        phone = normalize_phone(row["phone"] or "") or None
        if phone and not is_valid_phone(phone):
            self.report.flag(T.BAD_PHONE, f"{name} (#{_id(row)})")
            phone = None
        elif phone is None:
            self.report.flag(T.NO_PHONE, f"{name} (#{_id(row)})")
        person = self._by_phone(phone)
        if person is None:
            person = Person(name=name or T.NAMELESS, phone=phone, role=Role.CLIENT,
                            student_type=StudentType.ONLINE)
            if created := _moment(row.get("created_at")):
                person.created_at = created
            self.db.add(person)
            self.db.flush()
            self.report.counts["students_new"] += 1
        elif person.role != Role.CLIENT:
            self.report.flag(T.STAFF_PHONE, name)
            return None
        else:
            return self._matched(row, name, person)
        self.link("person", _id(row), person.id)
        return person

    def _matched(self, row: Row, name: str, person: Person) -> Person:
        self.report.counts["students_matched"] += 1
        self.report.flag(T.MATCHED, f"{name} ← {person.name}")
        self.link("person", _id(row), person.id)
        return person

    def _by_phone(self, phone: str | None) -> Person | None:
        if phone is None:
            return None
        return self.db.scalar(
            select(Person).where(or_(Person.phone == phone, Person.phone2 == phone))
            .order_by(Person.id).limit(1)
        )

    def _profile(self, row: Row, person: Person) -> None:
        joined = _moment(row.get("created_at"))
        born = _short_date(row.get("age"))
        if born and joined and joined.year - born.year < _YOUNGEST:
            if ("profile", _id(row)) not in self.links:
                self.report.flag(T.BAD_BIRTH, person.name)
            born = None
        old = {
            "gender": Gender.FEMALE if row.get("gender") == "1" else Gender.MALE,
            "birth_date": born, "height_cm": _number(row.get("height"), 50, 260),
            "job": _clean(row.get("job"), 150), "goal": _clean(row.get("goals"), 300),
            "injuries": _clean(row.get("damage"), 500),
            "description": _clean(row.get("description"), 3000),
        }
        if ("profile", _id(row)) in self.links:
            return
        profile = self.db.get(BodyProfile, person.id)
        if profile is None:
            profile = BodyProfile(person_id=person.id)
            self.db.add(profile)
        for key, value in old.items():
            if getattr(profile, key) is None:
                setattr(profile, key, value)
        weight = _number(row.get("Weight"), 20, 400)
        if weight and joined:
            self.db.add(BodyMeasurement(
                person_id=person.id, measured_on=joined.date(), weight=weight
            ))
            self.report.counts["first_weights"] += 1
        self.link("profile", _id(row), person.id)
        self.report.counts["profiles"] += 1

    # --- the exercise bank ---

    def bank(self) -> None:
        by_name = {e.name.lower(): e for e in exercises_service.list_all(self.db)}
        for row in _live(self.tables, "categories"):
            known = self.links.get(("exercise", _id(row)))
            exercise = self.db.get(Exercise, known) if known is not None else None
            if known is not None and exercise is None:
                continue
            if exercise is None:
                name = " ".join(html.unescape(row["name"] or "").split())[:150]
                exercise = by_name.get(name.lower())
                if exercise is None:
                    exercise = Exercise(name=name)
                    self.db.add(exercise)
                    self.db.flush()
                    by_name[name.lower()] = exercise
                    self.report.counts["exercises"] += 1
                else:
                    self.report.counts["exercises_merged"] += 1
                self.link("exercise", _id(row), exercise.id)
            self.exercises[_id(row)] = exercise.id
            if not exercise.image_version and exercise.id not in self.pictures:
                if (path := self.photo(row.get("image"))) is not None:
                    self.pictures[exercise.id] = path
        used = set(self.exercises.values())
        without = [e for e in by_name.values()
                   if e.id in used and not e.image_version and e.id not in self.pictures]
        self.report.counts["pictures"] = len(self.pictures)
        self.report.counts["pictures_missing"] = len(without)

    # --- programs ---

    def programs(self) -> None:
        lines: dict[int, list[tuple[WorkoutSection, Row]]] = {}
        for table, section in (("hots", WorkoutSection.WARMUP),
                               ("program_tamrinies", WorkoutSection.MAIN),
                               ("abses", WorkoutSection.CORE), ("cardios", WorkoutSection.CARDIO)):
            for row in _live(self.tables, table):
                lines.setdefault(_id(row, "user_date_id"), []).append((section, row))
        plan_type = self._plan_type()
        for day in _live(self.tables, "user_dates"):
            person = self.people.get(_id(day, "user_id"))
            if ("workout", _id(day)) in self.links or person is None:
                continue
            on, rows = _short_date(day.get("date")), lines.get(_id(day), [])
            if on is None or not rows:
                self.report.flag(T.EMPTY_PROGRAM, f"{person.name} ({day.get('date')})")
                continue
            self._program(day, on, person, plan_type, rows)

    def _plan_type(self) -> PlanType:
        found = self.db.scalar(select(PlanType).where(PlanType.key == workouts_service.TYPE_KEY))
        if found is None:
            found = PlanType(key=workouts_service.TYPE_KEY, title=T.PLAN_TYPE, sort_order=0)
            self.db.add(found)
            self.db.flush()
        return found

    def _program(
        self, day: Row, on: date, person: Person, plan_type: PlanType,
        rows: list[tuple[WorkoutSection, Row]],
    ) -> None:
        sent = datetime.combine(on, time(12), UTC)
        assignment = PlanAssignment(
            person_id=person.id, plan_type_id=plan_type.id, title=T.PROGRAM_TITLE,
            created_by=SOURCE, created_at=sent,
        )
        rests = Counter(_clean(r.get("rest_between")) for s, r in rows if "rest_between" in r)
        rests.pop(None, None)
        workout = Workout(
            person_id=person.id, assignment=assignment, title=T.PROGRAM_TITLE, program_date=on,
            created_by=SOURCE, created_at=sent,
            rest_between=rests.most_common(1)[0][0] if rests else None,
            items=[self._item(s, row, order) for order, (s, row) in enumerate(rows)],
        )
        self.db.add(workout)
        self.db.flush()
        self.link("workout", _id(day), workout.id)
        self.report.counts["programs"] += 1
        self.report.counts["program_lines"] += len(rows)

    def _item(self, section: WorkoutSection, row: Row, order: int) -> WorkoutItem:
        item = WorkoutItem(section=section, sort_order=order)
        if row.get("category_id_one"):
            item.exercise_id = self.exercises.get(_id(row, "category_id_one"))
        if row.get("category_id_two"):
            item.pair_id = self.exercises.get(_id(row, "category_id_two"))
        item.speed = _clean(row.get("speed"))
        if section == WorkoutSection.WARMUP:
            item.amount, item.pair_amount = _clean(row["number_one"]), _clean(row["number_two"])
        elif section == WorkoutSection.CARDIO:
            item.name = _clean(row["name"], 150) or T.CARDIO
            item.amount, item.note = _clean(row["time"]), _clean(row["description"], 1500)
        else:
            item.one_rm = _clean(row.get("one_RM"))
            item.sets = self._sets(row)
        return item

    @staticmethod
    def _sets(row: Row) -> list[WorkoutSet]:
        """Up to four lines of figures; `hit_set` says how many the coach had opened."""
        shown = int(row["hit_set"]) if (row.get("hit_set") or "").isdigit() else 1
        sets = []
        for n, suffix in enumerate(("", "1", "2", "3")[:max(1, shown)]):
            values = {key: _clean(row.get(f"{column}{suffix}")) for key, column in _SET_COLUMNS}
            if any(values.values()):
                sets.append(WorkoutSet(sort_order=n, **values))
        return sets

    # --- measurements and their photos ---

    def measurements(self) -> None:
        days = {_id(d): d for d in _live(self.tables, "user_date_charts")}
        for row in _live(self.tables, "size_charts"):
            person = self.people.get(_id(row, "user_id"))
            if person is None:
                continue
            known = self.links.get(("measurement", _id(row)))
            measurement = self.db.get(BodyMeasurement, known) if known is not None else None
            if known is not None and measurement is None:
                continue
            if measurement is None:
                measurement = self._measurement(row, days, person)
            if measurement is not None:
                self._photos(row, measurement, person)

    def _measurement(
        self, row: Row, days: dict[int, Row], person: Person
    ) -> BodyMeasurement | None:
        on = parse_jalali((days.get(_id(row, "user_date_chart_id")) or {}).get("date_chart") or "")
        if on is None:
            self.report.flag(T.BAD_MEASURE_DATE, person.name)
            return None
        sizes = {}
        for key, column in _SIZE_COLUMNS.items():
            sizes[key] = _number(row.get(column), *((20, 400) if key == "weight" else (5, 300)))
            if sizes[key] is None and _clean(row.get(column)):
                self.report.flag(T.BAD_SIZE, f"{person.name}: {column} = {row[column]}")
        measurement = BodyMeasurement(person_id=person.id, measured_on=on, **sizes)
        self.db.add(measurement)
        self.db.flush()
        self.link("measurement", _id(row), measurement.id)
        self.report.counts["measurements"] += 1
        return measurement

    def _photos(self, row: Row, measurement: BodyMeasurement, person: Person) -> None:
        """The old panel stored the first photo's address for all three; keep it once."""
        addresses = list(dict.fromkeys(
            a for a in (row.get("image"), row.get("image1"), row.get("image2")) if a
        ))
        have = {photo.slot for photo in measurement.photos}
        for slot, address in enumerate(addresses, start=1):
            if slot in have:
                continue
            path = self.photo(address)
            if path is None:
                self.report.counts["body_photos_missing"] += 1
                continue
            self.report.counts["body_photos"] += 1
            self.body_photo(measurement, slot, path, person)

    def body_photo(
        self, measurement: BodyMeasurement, slot: int, path: Path, person: Person
    ) -> None:
        photo = BodyPhoto(slot=slot, file=f"{SOURCE}-{measurement.id}-{slot}.webp")
        target = body_service.path_of(photo)
        try:
            pictures.save(path.read_bytes(), target, body_service.PHOTO_SIDE)
        except ValidationError:
            self.report.flag(T.BAD_PICTURE, f"{person.name}: {path.name}")
            return
        self.new_files.append(target)
        measurement.photos.append(photo)

    def exercise_pictures(self) -> None:
        for exercise_id, path in self.pictures.items():
            exercise = self.db.get(Exercise, exercise_id)
            target = exercises_service.path_of(exercise_id)
            try:
                pictures.save(path.read_bytes(), target, exercises_service.SIDE, animated=True)
            except ValidationError:
                self.report.flag(T.BAD_PICTURE, f"{exercise.name}: {path.name}")
                continue
            self.new_files.append(target)
            exercise.image_version += 1


def run(
    db: Session, dump: str, photos: Path | None = None, apply: bool = False,
    same: dict[int, int] | None = None,
) -> Report:
    """Import, or (without `apply`) do it all and take it back, for the report alone."""
    job = _Import(db, mysql_dump.rows(dump), photos, same)
    try:
        job.students()
        job.bank()
        job.programs()
        job.measurements()
        if apply:
            job.exercise_pictures()
            db.commit()
        else:
            db.rollback()
    except BaseException:
        db.rollback()
        for path in job.new_files:
            path.unlink(missing_ok=True)
        raise
    if not apply:
        for path in job.new_files:
            path.unlink(missing_ok=True)
    return job.report
