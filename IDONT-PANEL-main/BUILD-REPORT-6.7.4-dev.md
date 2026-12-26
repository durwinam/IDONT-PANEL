# PasarGuardPro 6.7.4-dev — Combined Engineering Report

## Scope
- Panel source remains based on the 6.7.3-dev source; no broad rewrite of official subscription, host, or core configuration flows was made.
- Node is upgraded to 0.6.8-dev with MTProto input/config hardening and systemd resilience tuning.
- The Panel's existing `speed_limit_mbps` storage/form support is retained. Node-side per-user traffic enforcement is not implemented in this release because the current Xray user model does not expose a per-user rate shaper and a safe enforcement backend has not been validated.

## Validation
- Python `compileall` for Panel application sources.
- Shell syntax checks for Panel and Node install/update scripts.
- Go formatting check for changed Node sources.
- ZIP integrity and SHA256 checks.

## Not performed
- Go build/tests (Go 1.27.3 required; local Go 1.23.2).
- Full Panel test suite / database-backed migrations.
- Dashboard dependency install/build.
- Live MTProto connectivity, real Xray traffic shaping, live subscription endpoints, or VPS deployment.
