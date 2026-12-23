"""The old Laravel panel's import, on an invented dump."""
# ruff: noqa: E501  (dump lines are what they are)

import io

import pytest
from PIL import Image

from app.core.config import get_settings
from app.models import BodyMeasurement, BodyProfile, Exercise, Person, Role, StudentType, Workout
from app.services import laravel_import, mysql_dump
from app.services import persons as persons_service
from app.services import plans as plans_service

DUMP = r"""
INSERT INTO `users` (`id`, `first_name`, `last_name`, `phone`, `gender`, `goals`, `height`, `Weight`, `age`, `damage`, `job`, `hit`, `description`, `created_at`) VALUES
(1, 'Coach', 'Boss', '09120000001', 0, NULL, NULL, NULL, '90-01-01', NULL, NULL, '0', NULL, '2023-04-01 10:00:00'),
(2, 'Sara', 'O\'Hara', '09121111111', 1, 'Fitness', '168', '70.5', '95-03-21', '-', 'nurse', '1', '<p>back &amp; knee</p>', '2023-05-01 10:00:00'),
(3, 'Ali', 'New', '09122222222', 0, 'Bulk', NULL, NULL, '23-05-02', NULL, NULL, '1', NULL, '2023-05-02 10:00:00'),
(4, 'No', 'Phone', NULL, 0, NULL, NULL, NULL, '88-01-01', NULL, NULL, '1', NULL, '2023-05-03 10:00:00');
INSERT INTO `categories` (`id`, `name`, `image`, `deleted_at`) VALUES
(10, 'Bench Press', 'https://old.example/storage/photos/a.png', NULL),
(11, 'bench press', 'https://old.example/storage/photos/zz.png', NULL),
(12, 'Fly; (cable), \'wide\'', NULL, NULL);
INSERT INTO `user_dates` (`id`, `date`, `user_id`, `deleted_at`) VALUES
(20, '24-01-10', 2, NULL), (21, '24-01-11', 2, '2024-02-01 00:00:00'), (22, '24-01-12', 3, NULL);
INSERT INTO `program_tamrinies` (`id`, `category_id_one`, `category_id_two`, `one_RM`, `ints`, `sets`, `reps`, `wt`, `tempo`, `rest`, `ints1`, `sets1`, `reps1`, `wt1`, `tempo1`, `rest1`, `hit_set`, `user_id`, `user_date_id`, `deleted_at`) VALUES
(30, 11, 12, '-', '70%', '3', '12', '-', '2020', '1min', '80%', '2', '8', '-', '2020', '1min', '2', 2, 20, NULL),
(31, 10, NULL, '-', '70%', '3', '12', '-', '2020', '1min', NULL, NULL, NULL, NULL, NULL, NULL, '1', 2, 20, '2024-02-01 00:00:00');
INSERT INTO `hots` (`id`, `category_id_one`, `category_id_two`, `number_one`, `number_two`, `rest_between`, `speed`, `user_date_id`, `user_id`, `deleted_at`) VALUES
(40, 10, NULL, '3', NULL, '2min', 'lvl 5', 20, 2, NULL);
INSERT INTO `user_date_charts` (`id`, `date_chart`, `user_id`) VALUES (50, '1402-10-20', 2);
INSERT INTO `size_charts` (`id`, `chest`, `waist`, `weight`, `image`, `image1`, `image2`, `user_id`, `user_date_chart_id`) VALUES
(60, '95', 'x', '69', '/storage/photos/a.png', '/storage/photos/a.png', '/storage/photos/a.png', 2, 50);
"""


@pytest.fixture()
def photos(tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "upload_dir", tmp_path / "up")
    folder = tmp_path / "photos"
    folder.mkdir()
    buffer = io.BytesIO()
    Image.new("RGB", (300, 200), (10, 200, 90)).save(buffer, "PNG")
    (folder / "a.png").write_bytes(buffer.getvalue())
    return folder


def test_the_dump_reader_handles_quotes_brackets_and_nulls():
    rows = mysql_dump.rows(DUMP)
    assert rows["users"][1]["last_name"] == "O'Hara" and rows["users"][1]["age"] == "95-03-21"
    assert rows["categories"][2]["name"] == "Fly; (cable), 'wide'"
    assert rows["categories"][2]["image"] is None and len(rows["user_dates"]) == 3


def test_a_trial_run_saves_nothing(db, photos):
    report = laravel_import.run(db, DUMP, photos)
    assert report.counts["students_new"] == 3 and report.counts["programs"] == 1
    assert db.query(Person).count() == 0 and db.query(Exercise).count() == 0
    assert not list(photos.parent.glob("up/**/*.webp"))


def test_students_are_matched_by_phone_and_only_gaps_are_filled(db, photos):
    sara = persons_service.create(db, name="سارا", phone="09121111111")
    db.add(BodyProfile(person_id=sara.id, goal="هدف مربی"))
    db.commit()
    report = laravel_import.run(db, DUMP, photos, apply=True)
    db.expire_all()
    assert (report.counts["students_matched"], report.counts["students_new"]) == (1, 2)
    assert db.get(Person, sara.id).name == "سارا"
    profile = db.get(BodyProfile, sara.id)
    assert (profile.goal, profile.height_cm, profile.description) == ("هدف مربی", 168, "back & knee")
    ali = persons_service.get_by_phone(db, "09122222222")
    assert ali.student_type == StudentType.ONLINE
    assert ali.body_profile.birth_date is None  # the form's default, not a birthday
    assert "Ali New" in report.text() and "No Phone" in report.text()

    program = db.query(Workout).one()
    assert program.person_id == sara.id and program.program_date.isoformat() == "2024-01-10"
    warm, main = program.items
    assert (warm.amount, warm.speed, program.rest_between) == ("3", "lvl 5", "2min")
    assert main.exercise.name == "Bench Press" and main.pair.name.startswith("Fly")
    assert [s.reps for s in main.sets] == ["12", "8"] and main.sets[0].weight is None
    assert main.exercise.image_version == 1
    listed = plans_service.list_assignments(db, person_id=sara.id)
    assert [a.workout.id for a in listed] == [program.id]
    sized = db.query(BodyMeasurement).filter_by(waist=None, chest=95).one()
    assert sized.measured_on.isoformat() == "2024-01-10" and len(sized.photos) == 1


def test_a_second_run_adds_nothing_and_revives_nothing(db, photos):
    laravel_import.run(db, DUMP, None, apply=True)
    db.expire_all()
    ali = persons_service.get_by_phone(db, "09122222222")
    persons_service.delete(db, ali.id)
    db.expire_all()
    before = [db.query(m).count() for m in (Person, Exercise, Workout, BodyMeasurement)]
    report = laravel_import.run(db, DUMP, photos, apply=True)  # this time with the photos
    db.expire_all()
    assert [db.query(m).count() for m in (Person, Exercise, Workout, BodyMeasurement)] == before
    assert report.counts["pictures"] == 1 and report.counts["body_photos"] == 1
    assert db.query(Exercise).filter_by(name="Bench Press").one().image_version == 1


def test_an_old_student_can_be_joined_to_a_person_by_hand(db, photos):
    coach = persons_service.create(db, name="مربی", role=Role.COACH)
    report = laravel_import.run(db, DUMP, None, apply=True, same={4: coach.id})
    assert (report.counts["students_matched"], report.counts["students_new"]) == (1, 2)
    assert "No Phone ← مربی" in report.text()
    assert db.query(Person).filter_by(name="No Phone").count() == 0
    assert db.get(Person, coach.id).role == Role.COACH
