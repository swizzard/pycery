from unittest import mock
from unittest import TestCase
from ..pycery import (
    Choices,
    FlatteningError,
    LiteralSegment,
    Segments,
    SubstitutionId,
    Substitutions,
    SubstitutionsError,
)


class TestSubstitutionId(TestCase):
    def test_ok(self):
        expected_subst_id = "subst"
        orig = "#subst#"
        subst_id = SubstitutionId.from_str(orig)
        self.assertEqual(subst_id.substitution_id, expected_subst_id)

    def test_not_ok(self):
        with self.assertRaises(ValueError):
            SubstitutionId.from_str("invalid")

    def test_orig(self):
        orig = "subst"
        subst_id = SubstitutionId(orig)
        expected = f"#{orig}#"
        self.assertEqual(expected, subst_id.orig)


class TestSegments(TestCase):
    def test_from_str_all_literal(self):
        s = "entirely literal string"
        segs = Segments.from_str(s)
        expected_segments = [LiteralSegment(s)]
        self.assertEqual(segs.segments, expected_segments)

    def test_from_str_substs(self):
        s = "the #foo# looked #bar# at me"
        expected_segments = [
            LiteralSegment("the "),
            SubstitutionId("foo"),
            LiteralSegment(" looked "),
            SubstitutionId("bar"),
            LiteralSegment(" at me"),
        ]
        segs = Segments.from_str(s)
        self.assertEqual(segs.segments, expected_segments)

    def test_all_flattened_flattened(self):
        segs = [LiteralSegment("foo"), LiteralSegment("bar")]
        segments = Segments(segs)
        self.assertTrue(segments.all_flattened)

    def test_all_flattened_not_flattened(self):
        segs = [LiteralSegment("foo"), SubstitutionId("#subst#"), LiteralSegment("bar")]
        segments = Segments(segs)
        self.assertFalse(segments.all_flattened)

    def test_concatenate_flattened(self):
        segs = [LiteralSegment("foo "), LiteralSegment("bar")]
        segments = Segments(segs)
        expected = "foo bar"
        actual = segments.concatenate()
        self.assertEqual(actual, expected)

    def test_concatenate_not_flattened(self):
        segs = [LiteralSegment("foo"), SubstitutionId("#subst#"), LiteralSegment("bar")]
        segments = Segments(segs)
        with self.assertRaises(FlatteningError):
            segments.concatenate()


class TestSubstitutions(TestCase):
    def test_substitute(self):
        segs = [LiteralSegment("foo"), LiteralSegment("bar")]
        other_segs = [LiteralSegment("baz")]
        good_key = SubstitutionId("#key#")
        other_key = SubstitutionId("#other#")
        choices = Choices(segs)
        other_choices = Choices(other_segs)
        with mock.patch.object(choices, "pick") as mock_pick:
            substs = Substitutions({good_key: choices, other_key: other_choices})
            mock_pick.return_value = segs[0]
            expected = segs[0]
            actual = substs.substitute(good_key)
            self.assertEqual(expected, actual)

    def test_from_dict(self):
        foos = ["ant", "bear", "cat"]
        bars = ["do", "eat", "fly"]
        dct = {"#foo#": foos, "#bar#": bars, "#origin#": ["the #foo# said #bar#"]}
        expected_foo_choices = Choices([Segments([LiteralSegment(f)]) for f in foos])
        expected_bar_choices = Choices([Segments([LiteralSegment(b)]) for b in bars])
        expected_origin_choices = Choices(
            [
                Segments(
                    [
                        LiteralSegment("the "),
                        SubstitutionId("foo"),
                        LiteralSegment(" said "),
                        SubstitutionId("bar"),
                    ]
                )
            ]
        )
        expected_substs = {
            SubstitutionId("foo"): expected_foo_choices,
            SubstitutionId("bar"): expected_bar_choices,
            SubstitutionId("origin"): expected_origin_choices,
        }
        actual_substitutions = Substitutions.from_dict(dct)
        for key, value in expected_substs.items():
            actual_segments = actual_substitutions.substitutions[key]
            self.assertEqual(value, actual_segments, key)

    def test_from_dict_invalid(self):
        foos = ["ant", "bear", "cat"]
        bars = ["do", "eat", "fly"]
        dct = {"#foo#": foos, "#bar#": bars, "#origin#": ["the #baz# #foo# said #bar#"]}
        with self.assertRaises(SubstitutionsError):
            Substitutions.from_dict(dct)
