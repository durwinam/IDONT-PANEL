from pydantic import BaseModel, Field, field_validator, model_validator


class NodeInboundPolicyItem(BaseModel):
    inbound_tag: str = Field(min_length=1, max_length=256)
    enabled: bool = True
    quota_bytes: int | None = Field(default=None, ge=1, le=9_223_372_036_854_775_807)
    usage_coefficient: float = Field(default=1.0, ge=0, le=1000)
    # None preserves compatibility with older clients: non-neutral values are
    # treated as explicit overrides, while neutral 1.0 inherits the Node factor.
    usage_coefficient_override: bool | None = None
    reset_usage: bool = False

    @field_validator("inbound_tag")
    @classmethod
    def strip_tag(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Inbound tag cannot be empty")
        return value


class NodeInboundPolicyUpdate(BaseModel):
    items: list[NodeInboundPolicyItem] = Field(min_length=1, max_length=1000)

    @model_validator(mode="after")
    def unique_tags(self):
        tags = [item.inbound_tag for item in self.items]
        if len(tags) != len(set(tags)):
            raise ValueError("Inbound tags must be unique")
        return self


class NodeInboundPolicyView(BaseModel):
    inbound_tag: str
    enabled: bool
    quota_bytes: int | None = None
    usage_coefficient: float = 1.0
    usage_coefficient_override: bool = False
    used_bytes: int = 0
    quota_reached: bool = False
    sync_pending: bool = False
