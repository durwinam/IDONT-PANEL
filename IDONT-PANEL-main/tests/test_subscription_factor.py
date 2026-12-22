from app.subscription.factor import format_factor, tag_remark


def test_inbound_factor_suffix_is_only_added_for_non_unit_factor():
    assert tag_remark("Germany", 1.0) == "Germany"
    assert tag_remark("Germany", 2.0) == "Germany x2"
    assert tag_remark("Germany x2", 2.0) == "Germany x2"


def test_factor_format_is_compact():
    assert format_factor(2.0) == "2"
    assert format_factor(1.5) == "1.5"
