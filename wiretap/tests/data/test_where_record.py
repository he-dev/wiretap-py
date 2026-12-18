import pytest

from wiretap.data.where_record import where_exc, where_extra, where_in


class TestWhereExc:

    @pytest.mark.parametrize("exc_type", [str, 42])
    def test_rejects_arguments_that_are_not_exception_classes(self, exc_type: object) -> None:
        with pytest.raises(TypeError, match="exception class derived from BaseException"):
            where_exc(exc_type)  # type: ignore[arg-type]



class TestWhereIn:

    def test_requires_at_least_one_value(self) -> None:
        with pytest.raises(TypeError):
            where_in(where_extra)
