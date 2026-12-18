from wiretap import OKAY, Extra, extra


class TestOrOperator:

    def test_preserves_empty_mappings_as_property_values(self) -> None:
        fields = extra("options", {}) | extra("properties", {})
        assert fields["properties"] == {"options": {}, "properties": {}}

    def test_merges_nested_dictionaries_without_mutating_either_operand(self) -> None:
        customer = extra("customer.id", 42)
        fields = {"properties": {"customer": {"id": 7, "name": "Alice"}}}

        result = customer | fields
        assert isinstance(result, Extra)
        assert result == fields
        assert fields | customer == {"properties": {"customer": {"id": 42, "name": "Alice"}}}
        assert customer == {"properties": {"customer": {"id": 42}}}
        assert fields["properties"]["customer"]["id"] == 7



class TestInPlaceOrOperator:

    def test_updates_the_left_operand_without_changing_shared_event_fields(self) -> None:
        fields = Extra(OKAY)
        original = fields
        fields |= {"activity": {"branch": "cached"}}

        assert fields is original
        assert fields == {"activity": {"event": "okay", "status": "ended", "branch": "cached"}}
        assert OKAY == {"activity": {"event": "okay", "status": "ended"}}
