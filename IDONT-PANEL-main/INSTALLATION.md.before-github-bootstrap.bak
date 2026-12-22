# IDONT PANEL — Installation Reference

This guide documents the commands exposed by the bundled `install.sh` and the installed `idontpanel` management command. Run installation commands from the extracted project root unless stated otherwise.

## Download the Panel source from this repository

```bash
WORKDIR="$(mktemp -d /tmp/idont-panel.XXXXXX)"
curl --fail --location --retry 3 \
  "https://codeload.github.com/durwinam/IDONT-PANEL/tar.gz/refs/heads/main" \
  -o "$WORKDIR/source.tar.gz"
tar -xzf "$WORKDIR/source.tar.gz" -C "$WORKDIR" --strip-components=1
cd "$WORKDIR"
```

The archive is the Panel source snapshot. `--local-source` tells the installer to use that extracted snapshot and skip its optional GitHub source synchronization step.

## Install

Choose exactly one supported database:

```bash
sudo bash install.sh --local-source --database sqlite
sudo bash install.sh --local-source --database mysql
sudo bash install.sh --local-source --database mariadb
sudo bash install.sh --local-source --database postgresql
sudo bash install.sh --local-source --database timescaledb
```

## Installer options

```text
--database sqlite|mysql|mariadb|postgresql|timescaledb
--ssl
--no-ssl
--ssl-domain DOMAIN
--ssl-ip ADDRESS
--ssl-http-port PORT
--port PORT
--subscription-port PORT
--app-dir PATH
--data-dir PATH
--source-dir PATH
--local-source
--clean-install
--help
```

The secondary subscription port must differ from the main Panel port.

## Clean install warning

`--clean-install` is destructive. It removes the existing Panel `.env`, database and persistent Panel files after the installer confirmation flow. Back up and verify the database, `.env`, encryption key and persistent data first. Do not use it as an update command.

```bash
sudo bash install.sh --local-source --clean-install --database timescaledb
```

## Installed management commands

```bash
sudo idontpanel status
sudo idontpanel update
sudo idontpanel logs
sudo idontpanel restart
sudo idontpanel cli generate-temp-key
```

IDONT NODE is a separate project and is not installed or updated by the Panel installer/updater.

## Important implementation note

The Panel source archive is downloaded from `durwinam/IDONT-PANEL`. The installer currently retrieves pinned shared installer libraries and Compose templates from the upstream `PasarGuard/scripts` repository. These files support the installer workflow; they are not the Panel application source.
