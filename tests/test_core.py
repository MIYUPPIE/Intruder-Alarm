"""Gate tests for the deterministic core logic.

These cover the only places this project makes a real decision: which known face
a distance vector matches, how a file name becomes a label, and whether the
alarm cooldown has elapsed. No camera, network or ML library is needed, so the
whole file runs in well under a second.
"""

from intruder_alarm.core import alarm_due, match_face, name_from_filename


# --------------------------------------------------------------------------- #
# match_face                                                                   #
# --------------------------------------------------------------------------- #
def test_match_face_picks_closest_within_tolerance():
    name, dist = match_face([0.7, 0.3, 0.9], ["amy", "ben", "cal"], tolerance=0.6)
    assert name == "ben"
    assert dist == 0.3


def test_match_face_returns_none_when_all_too_far():
    # Closest is 0.65, above the 0.6 tolerance -> intruder.
    name, dist = match_face([0.8, 0.65, 0.9], ["amy", "ben", "cal"], tolerance=0.6)
    assert name is None
    assert dist == 0.65


def test_match_face_boundary_is_inclusive():
    name, _ = match_face([0.6], ["amy"], tolerance=0.6)
    assert name == "amy"


def test_match_face_no_known_faces():
    name, dist = match_face([], [], tolerance=0.6)
    assert name is None
    assert dist is None


def test_match_face_tighter_tolerance_rejects_weak_match():
    assert match_face([0.55], ["amy"], tolerance=0.6)[0] == "amy"
    assert match_face([0.55], ["amy"], tolerance=0.5)[0] is None


# --------------------------------------------------------------------------- #
# name_from_filename                                                           #
# --------------------------------------------------------------------------- #
def test_name_from_filename_strips_extension_and_titlecases():
    assert name_from_filename("olayemi.jpg") == "Olayemi"


def test_name_from_filename_handles_underscores_and_path():
    assert name_from_filename("/data/known/john_doe.png") == "John Doe"


def test_name_from_filename_handles_spaces():
    assert name_from_filename("jane smith.jpeg") == "Jane Smith"


# --------------------------------------------------------------------------- #
# alarm_due                                                                    #
# --------------------------------------------------------------------------- #
def test_alarm_due_first_time():
    assert alarm_due(None, now=100.0, cooldown_seconds=10) is True


def test_alarm_due_within_cooldown_is_false():
    assert alarm_due(last_alarm_ts=100.0, now=105.0, cooldown_seconds=10) is False


def test_alarm_due_after_cooldown_is_true():
    assert alarm_due(last_alarm_ts=100.0, now=112.0, cooldown_seconds=10) is True


def test_alarm_due_exactly_at_cooldown_is_true():
    assert alarm_due(last_alarm_ts=100.0, now=110.0, cooldown_seconds=10) is True
