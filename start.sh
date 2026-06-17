#!/bin/bash
set -Eeuo pipefail

# Desktop launcher for HiStock.
# Builds the Tauri desktop app and opens it. The desktop app owns the local
# Python backend lifecycle.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FRONTEND_DIR="$SCRIPT_DIR/frontend"
TARGET_DIR="$SCRIPT_DIR/.tauri-target"

info() { echo "[INFO]  $*"; }
success() { echo "[ OK ]  $*"; }
warn() { echo "[WARN]  $*"; }
error() { echo "[ERR ]  $*" 1>&2; }

command_exists() { command -v "$1" >/dev/null 2>&1; }

ensure_brew_on_macos() {
  if [[ "${OSTYPE:-}" == darwin* ]] && ! command_exists brew; then
    error "Homebrew is not installed. Please install Homebrew first: https://brew.sh/"
    exit 1
  fi
}

ensure_tool() {
  local tool_name="$1"
  local brew_formula="${2:-$1}"

  if command_exists "$tool_name"; then
    success "$tool_name is installed ($($tool_name --version 2>/dev/null | head -n1 || echo version unknown))"
    return 0
  fi

  case "$(uname -s)" in
    Darwin)
      ensure_brew_on_macos
      info "Installing $tool_name via Homebrew..."
      brew install "$brew_formula"
      ;;
    Linux)
      if [[ "$tool_name" == "bun" ]]; then
        info "Installing bun..."
        curl -fsSL https://bun.sh/install | bash
        [[ -x "$HOME/.bun/bin/bun" ]] && export PATH="$HOME/.bun/bin:$PATH"
      elif [[ "$tool_name" == "uv" ]]; then
        info "Installing uv..."
        curl -LsSf https://astral.sh/uv/install.sh | sh
        [[ -x "$HOME/.local/bin/uv" ]] && export PATH="$HOME/.local/bin:$PATH"
      else
        error "$tool_name is required. Please install it and retry."
        exit 1
      fi
      ;;
    *)
      error "$tool_name is required. Please install it and retry."
      exit 1
      ;;
  esac

  if ! command_exists "$tool_name"; then
    error "$tool_name installation failed. Please install it manually and retry."
    exit 1
  fi
}

ensure_rust() {
  if command_exists cargo; then
    success "cargo is installed ($(cargo --version 2>/dev/null | head -n1 || echo version unknown))"
    return 0
  fi

  error "Rust/Cargo is required to build the desktop app."
  error "Install it from https://rustup.rs/ and retry."
  exit 1
}

prepare_dependencies() {
  info "Sync Python dependencies..."
  uv sync --group dev
  uv run python -m histock.server.db.init_db
  success "Python dependencies ready"

  if [[ ! -d "$FRONTEND_DIR" ]]; then
    error "Desktop UI directory not found: $FRONTEND_DIR"
    exit 1
  fi

  info "Install desktop UI dependencies..."
  (cd "$FRONTEND_DIR" && bun install)
  success "Desktop UI dependencies ready"
}

build_desktop() {
  info "Building HiStock desktop app..."
  (cd "$FRONTEND_DIR" && bun run desktop:build:debug)
  success "Desktop app built"
}

open_desktop() {
  case "$(uname -s)" in
    Darwin)
      local app_path="$TARGET_DIR/debug/bundle/macos/HiStock.app"
      if [[ -d "$app_path" ]]; then
        info "Opening $app_path"
        open -n "$app_path"
      else
        local bin_path="$TARGET_DIR/debug/histock"
        [[ -x "$bin_path" ]] || { error "Desktop binary not found: $bin_path"; exit 1; }
        "$bin_path" &
      fi
      ;;
    Linux)
      local bin_path="$TARGET_DIR/debug/histock"
      [[ -x "$bin_path" ]] || { error "Desktop binary not found: $bin_path"; exit 1; }
      "$bin_path" &
      ;;
    *)
      warn "Desktop app built. Open it from: $TARGET_DIR/debug"
      ;;
  esac
}

print_usage() {
  cat <<'EOF'
Usage: ./start.sh [options]

Options:
  --build-only   Build the desktop app without opening it
  -h, --help     Show help
EOF
}

main() {
  local build_only=0

  while [[ $# -gt 0 ]]; do
    case "$1" in
      --build-only) build_only=1; shift ;;
      -h|--help) print_usage; exit 0 ;;
      *) error "Unknown argument: $1"; print_usage; exit 1 ;;
    esac
  done

  ensure_tool bun oven-sh/bun/bun
  ensure_tool uv uv
  ensure_rust
  prepare_dependencies
  build_desktop

  if (( ! build_only )); then
    open_desktop
  fi
}

main "$@"
