import pytest

from wiretap.util.lookup_value import lookup_value


def test_lookup_value_follows_dotted_keys():
    data = {"activity": {"event": "LAST"}, "trace": {"parent_id": None}}

    assert lookup_value(data, "activity.event") == "LAST"
    assert lookup_value(data, "trace.parent_id") is None


@pytest.mark.parametrize(
    ("data", "marked_key"),
    [
        ({}, "!foo.bar.baz.qux"),
        ({"foo": {"bar": {}}}, "foo.bar!baz.qux"),
        ({"foo": {"bar": None}}, "foo.bar!baz.qux"),
    ],
)
def test_lookup_value_marks_first_unmatched_key(
        data,
        marked_key
):
    with pytest.raises(KeyError) as error:
        lookup_value(data, "foo.bar.baz.qux")

    assert error.value.args == (f'Partial key match for "{marked_key}"',)
