from pydantic import BaseModel, Field, field_validator, model_validator

_UNSAFE_REMARK_CHARS = frozenset("<>\"'`\\")


def _remark_is_unsafe(value: str) -> bool:
    # Spaces and emoji are valid in host names (e.g. "Fast NL", "TUN | ALL"); only markup/control characters are rejected.
    return any(ch in _UNSAFE_REMARK_CHARS or not ch.isprintable() for ch in value)


class PersonalHostPreference(BaseModel):
    host_id: int = Field(gt=0)
    remark: str | None = Field(default=None, min_length=1, max_length=256)
    priority: int | None = Field(default=None, ge=0, le=100000)
    enabled: bool = True
    assigned: bool | None = None

    @field_validator("remark")
    @classmethod
    def validate_remark(cls, value: str | None):
        if value is not None and (not value.strip() or _remark_is_unsafe(value)):
            raise ValueError("Host display name must be non-empty plain text")
        return value.strip() if value is not None else None


class PersonalHostPreferenceList(BaseModel):
    items: list[PersonalHostPreference] = Field(default_factory=list, max_length=500)

    @model_validator(mode="after")
    def unique_hosts(self):
        ids = [item.host_id for item in self.items]
        if len(ids) != len(set(ids)):
            raise ValueError("Each host can appear only once")
        return self


class PersonalHostView(BaseModel):
    host_id: int
    original_remark: str
    remark: str
    original_priority: int
    priority: int
    inbound_tag: str | None = None
    enabled: bool = True
    assigned: bool = False
