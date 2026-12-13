# IDONT PANEL — Installation Reference

This guide documents the commands exposed by the bundled `install.sh` and the installed `idontpanel` management command. Run installation commands from the extracted project root unless stated otherwise.

## Quick install from this repository

```bash
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb
```

This command downloads and runs the IDONT PANEL bootstrap installer directly from GitHub. Do not append `--local-source` to this command. The `--local-source` option is intended for installations launched from a complete, locally extracted Panel source tree.

## Install

Choose exactly one supported database:

```bash
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database sqlite
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database mysql
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database mariadb
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database postgresql
sudo bash -c "$(curl -fsSL https://raw.githubusercontent.com/durwinam/IDONT-PANEL/main/install.sh)" @ install --database timescaledb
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
