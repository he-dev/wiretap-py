import pytest

from wiretap.util.lookup_value import lookup_value


class TestLookupValue:

    def test_resolves_nested_values_by_dotted_key(self):
        data = {"activity": {"event": "okay"}, "trace": {"parent_id": None}}

        assert lookup_value("activity.event", data) == "okay"
        assert lookup_value("trace.parent_id", data) is None

    @pytest.mark.parametrize(
        ("data", "marked_key"),
        [
            ({}, "!foo.bar.baz.qux"),
            ({"foo": {"bar": {}}}, "foo.bar!baz.qux"),
            ({"foo": {"bar": None}}, "foo.bar!baz.qux"),
        ],
    )
    def test_marks_the_first_unmatched_key_in_the_error(
            self,
            data,
            marked_key
    ):
        with pytest.raises(KeyError) as error:
            lookup_value("foo.bar.baz.qux", data)

        assert error.value.args == (f'Partial key match for "{marked_key}"',)
