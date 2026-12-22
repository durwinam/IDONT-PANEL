"""Address that users connect to for an MTProto proxy (direct node port or Iran tunnel forward port)."""


def effective_port(row) -> int:
    return row.forward_port if getattr(row, "tunnel_id", None) and getattr(row, "forward_port", None) else row.port
