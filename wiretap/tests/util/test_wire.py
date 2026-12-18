from wiretap import extra, wire


class TestWire:

    def test_preserves_empty_mappings_as_property_values(self) -> None:
        assert wire(extra("options", {}), properties={})["properties"] == {
            "options": {},
            "properties": {},
        }
