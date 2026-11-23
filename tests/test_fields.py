from dk_home_financing import fields
from dk_home_financing.config import Config


def test_every_config_field_is_in_exactly_one_group() -> None:
    grouped = [
        name for names in fields.FIELD_GROUPS.values() for name in names
    ]
    assert sorted(grouped) == sorted(Config.model_fields)
