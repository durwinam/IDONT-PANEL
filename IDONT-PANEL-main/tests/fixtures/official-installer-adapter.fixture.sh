SCRIPT_COMMIT_SHA="${SCRIPT_COMMIT_SHA:-__SCRIPT_COMMIT_SHA__}"
install_pasarguard_script() { echo original; }
is_pasarguard_installed() { echo original; }
update_pasarguard_script() { echo original; }
update_pasarguard() {
    $COMPOSE -f $COMPOSE_FILE -p "$APP_NAME" pull
}
uninstall_pasarguard_script() { echo original; }
uninstall_pasarguard() { echo original; }
uninstall_pasarguard_docker_images() { echo original; }
uninstall_pasarguard_data_files() { echo original; }
enable_pasarguard_ssl_env() {
    local cert_file="$1"
    local key_file="$2"
    local ca_type="${3:-public}"
    set_or_uncomment_env_var "UVICORN_SSL_CERTFILE" "$cert_file" true "$ENV_FILE"
}
disable_pasarguard_ssl_env() { echo disabled; }
install_pasarguard() {
    local pasarguard_version=$1
    local major_version=$2
    local database_type=$3
    FILES_URL_PREFIX="https://raw.githubusercontent.com/pasarguard/panel"
    COMPOSE_FILES_URL_PREFIX="https://raw.githubusercontent.com/pasarguard/scripts/main/docker-compose"
    mkdir -p "$DATA_DIR"
    mkdir -p "$APP_DIR"
    rm -f "$APP_DIR/${FRESH_RESTORE_MARKER:-.pasarguard-fresh-restore}"
    colorized_echo blue "Fetching .env file"
    harden_secret_file "$APP_DIR/.env"
    curl -fsL "$FILES_URL_PREFIX/main/.env.example" -o "$APP_DIR/.env"
    if [[ "$database_type" =~ ^(mysql|mariadb|postgresql|timescaledb)$ ]]; then
        curl -fsL "$COMPOSE_FILES_URL_PREFIX/pasarguard-$database_type.yml" -o "$COMPOSE_FILE"
    else
        curl -fsL "$FILES_URL_PREFIX/main/docker-compose.yml" -o "$COMPOSE_FILE"
        SQLALCHEMY_DATABASE_URL=$(sqlite_absolute_database_url "$db_driver_scheme" "$DATA_DIR/db.sqlite3")
    fi
    local target_image="pasarguard/panel:${pasarguard_version}"
    if [ "$pasarguard_version" == "latest" ]; then
        target_image="pasarguard/panel:latest"
    fi
    set_pasarguard_panel_image "$target_image"
}
check_existing_database_volumes() {
    case "$db_type" in
    mariadb|mysql)
        found_paths=("/var/lib/mysql/pasarguard")
        ;;
    postgresql|timescaledb)
        found_paths=("/var/lib/postgresql/pasarguard")
        found_named_volumes=("pgadmin")
        ;;
    esac
    docker volume ls --format '{{.Name}}' 2>/dev/null | grep -qE "^${prefixed_vol}$|^${vol_name}$"
    actual_vol=$(docker volume ls --format '{{.Name}}' 2>/dev/null | grep -E "^${prefixed_vol}$|^${vol_name}$" | head -n1)
}
setup_ssl_certificate() {
    if ! "$acme_bin" --issue -d "$domain" --standalone --httpport "$http_port" --force; then
        rm -rf "${HOME}/.acme.sh/${domain}" "$cert_dir" 2>/dev/null || true
        return 1
    fi
}
setup_ip_ssl_certificate() {
    if ! "$acme_bin" --issue \
        "${domain_args[@]}" \
        --standalone \
        --server letsencrypt \
        --certificate-profile shortlived \
        --days 6 \
        --httpport "$http_port" \
        --force; then
        rm -rf "${HOME}/.acme.sh/${ipv4}" "$cert_dir" 2>/dev/null || true
        [ -n "$ipv6" ] && rm -rf "${HOME}/.acme.sh/${ipv6}" 2>/dev/null || true
        return 1
    fi
}
pasarguard_cli() { CLI_PROG_NAME="pasarguard cli"; }
pasarguard_tui() { TUI_PROG_NAME="pasarguard tui"; }
install_command() {
    print_script_execution_header "pasarguard" "$SCRIPT_COMMIT_SHA" "install"
    echo "Installing $pasarguard_version version"
}
update_command() {
    echo "Pulling latest version"
    echo "Restarting pasarguard's services"
}
uninstall_command() {
    read -p "Do you really want to uninstall pasarguard? (y/n) "
    read -p "Do you want to remove pasarguard's data files too ($DATA_DIR)? (y/n) "
}
# Handle @ symbol if used in installation (skip it)
