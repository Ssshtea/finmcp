from agent.mcp_bridge import clean_schema, filter_args

def test_filter_args_drops_unknown_keys():
    assert filter_args({"": {}, "month": "2026-10"}, {"month"}) == {"month": "2026-10"}
    assert filter_args({"": {}}, set()) == {}
    assert filter_args({"x": 1}, None) == {"x": 1}

def test_clean_schema_flattens_optional_and_drops_noise():
    raw = {
        "properties": {
            "keyword": {"anyOf": [{"type": "string"}, {"type": "null"}],
                        "default": None, "title": "Keyword"},
            "limit": {"default": 20, "title": "Limit", "type": "integer"},
        },
        "title": "searchArguments",
        "type": "object",
    }
    assert clean_schema(raw) == {
        "properties": {"keyword": {"type": "string"}, "limit": {"type": "integer"}},
        "type": "object",
    }


def test_clean_schema_keeps_a_property_named_title():
    raw = {"properties": {"title": {"type": "string", "title": "Title"}},
           "type": "object"}
    assert "title" in clean_schema(raw)["properties"]