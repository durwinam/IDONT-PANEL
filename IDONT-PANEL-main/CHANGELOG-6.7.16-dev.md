# PasarGuardPro 6.7.17-dev

- Fixed host multiplier browser validation: integer values such as `1` are now valid with a zero-based step.
- Host multiplier now accepts `0` through `1000`; negative values remain invalid.
- Default remains `1.0` (unchanged factor).
- Dashboard and API validation rules are aligned.

Note: this change fixes input/API acceptance and persistence. It does not claim that per-Host multipliers are applied to billing usage; the existing usage accounting cannot reliably attribute shared inbound traffic to an individual Host alias.
