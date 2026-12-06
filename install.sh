#!/bin/sh
# Install and start the DATA 305 course assistant on macOS or Linux.
#
#   curl -fsSL https://raw.githubusercontent.com/Ajblenke/data305-final-project/main/install.sh | sh
#
# or, inside a copy of the repository:  sh install.sh
#
# It downloads the app into ~/data305-course-assistant (unless it runs inside a copy already),
# makes a Python environment in .venv with the pinned packages, asks for your OpenAI API key
# and keeps it in .env on this computer only, then starts the app and opens it in your browser.
# Running it again updates the app and keeps your key, classes and chats.
#
# Settings:
#   COURSE_APP_DIR=path        where to put the app (default ~/data305-course-assistant)
#   COURSE_APP_NO_START=1      install only; start later with: .venv/bin/python -m webapp.server
#   COURSE_APP_PORT=8306       the port on 127.0.0.1
#   COURSE_APP_REPO=url        where to download from (default the GitHub repository)

set -eu

REPO="${COURSE_APP_REPO:-https://github.com/Ajblenke/data305-final-project.git}"
TARBALL="https://github.com/Ajblenke/data305-final-project/archive/refs/heads/main.tar.gz"
DIR="${COURSE_APP_DIR:-$HOME/data305-course-assistant}"
PORT="${COURSE_APP_PORT:-8306}"

say() { printf '\n==> %s\n' "$1"; }
fail() { printf '\nError: %s\n' "$1" >&2; exit 1; }

# 1. The app's files.
if [ -f webapp/server.py ] && [ -f pyproject.toml ]; then
  DIR="$(pwd)"
  say "Using the copy of the app in $DIR"
elif [ -d "$DIR/.git" ] && command -v git >/dev/null 2>&1; then
  say "Updating the app in $DIR"
  git -C "$DIR" pull --ff-only || say "Could not update; keeping the version you have."
elif [ -f "$DIR/webapp/server.py" ]; then
  say "Using the app already in $DIR"
elif command -v git >/dev/null 2>&1; then
  say "Downloading the app into $DIR"
  git clone --depth 1 "$REPO" "$DIR"
else
  say "Downloading the app into $DIR (git is not installed, so as an archive)"
  mkdir -p "$DIR"
  curl -fsSL "$TARBALL" | tar -xz -C "$DIR" --strip-components 1
fi
cd "$DIR"

# 2. Python 3.11 or newer, in .venv.
find_python() {
  for candidate in python3.13 python3.12 python3.11 python3 python; do
    if command -v "$candidate" >/dev/null 2>&1 &&
       "$candidate" -c 'import sys, venv; sys.exit(0 if sys.version_info >= (3, 11) else 1)' >/dev/null 2>&1; then
      echo "$candidate"
      return 0
    fi
  done
  return 1
}

if [ -x .venv/bin/python ] && .venv/bin/python -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)'; then
  say "Updating the packages in .venv"
  .venv/bin/python -m pip install --quiet --disable-pip-version-check -e .
elif PYTHON="$(find_python)"; then
  say "Making .venv with $("$PYTHON" --version) and installing the packages (a minute or two)"
  "$PYTHON" -m venv .venv
  .venv/bin/python -m pip install --quiet --disable-pip-version-check -e .
else
  say "No Python 3.11 or newer found, so installing uv to get one"
  if ! command -v uv >/dev/null 2>&1; then
    curl -LsSf https://astral.sh/uv/install.sh | sh
    PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
  fi
  command -v uv >/dev/null 2>&1 || fail "uv did not install. Install Python 3.11 or newer from python.org, then run this again."
  uv venv --python 3.12 .venv
  uv pip install --python .venv/bin/python -e .
fi
.venv/bin/python -c 'import webapp.server' || fail "The packages did not install. Scroll up for the first error."

# 3. The OpenAI API key, kept in .env on this computer only.
# The same shape the setup page accepts: sk- and then letters, digits, "-" and "_", with no spaces or quotes.
key_ok() { printf '%s' "$1" | grep -Eq '^sk-[A-Za-z0-9_-]{20,300}$'; }
tidy_key() { printf '%s' "$1" | tr -d '[:space:]"'"'"; }
OLD="$(grep -E '^OPENAI_API_KEY=' .env 2>/dev/null | tail -n 1 | cut -d= -f2-)" || OLD=""
OLD="$(tidy_key "$OLD")"
if key_ok "$OLD"; then
  say "Your OpenAI API key is already in $DIR/.env"
elif ( : < /dev/tty > /dev/tty ) 2>/dev/null; then  # a terminal we can really open, even under "curl | sh"
  if [ -n "$OLD" ]; then
    say "The key in $DIR/.env does not look like an OpenAI API key, so paste it again"
  else
    say "The chat needs your own OpenAI API key (https://platform.openai.com/api-keys)"
  fi
  KEY=""
  for TRY in 1 2 3; do
    printf 'Paste it and press Enter (it is not shown; leave empty to type it on the page instead): ' > /dev/tty
    stty -echo < /dev/tty 2>/dev/null || true
    IFS= read -r KEY < /dev/tty || KEY=""
    stty echo < /dev/tty 2>/dev/null || true
    printf '\n' > /dev/tty
    KEY="$(tidy_key "$KEY")"
    if [ -z "$KEY" ] || key_ok "$KEY"; then
      break
    fi
    printf 'That does not look like an OpenAI API key: it starts with sk- and is one word. Try again.\n' > /dev/tty
    KEY=""
  done
  umask 077
  if [ -f .env ]; then
    grep -v '^OPENAI_API_KEY=' .env > .env.tmp || true
    mv .env.tmp .env
  fi
  if [ -n "$KEY" ]; then
    printf 'OPENAI_API_KEY=%s\n' "$KEY" >> .env
    chmod 600 .env
    say "Saved the key in $DIR/.env (only this computer has it)"
  else
    say "No key yet: the page will ask for it."
  fi
else
  say "No terminal to ask for the key here: the page will ask for it."
fi

START="cd \"$DIR\" && .venv/bin/python -m webapp.server --port $PORT"
if [ "${COURSE_APP_NO_START:-}" = "1" ]; then
  say "Installed. Start it with:  $START"
  exit 0
fi

# 4. Start the app and open it.
URL="http://127.0.0.1:$PORT/"
say "Starting the course assistant at $URL (press Ctrl-C to stop it; start it again with: $START)"
(
  sleep 3
  if command -v open >/dev/null 2>&1; then open "$URL"
  elif command -v xdg-open >/dev/null 2>&1; then xdg-open "$URL" >/dev/null 2>&1
  fi
) &
exec .venv/bin/python -m webapp.server --port "$PORT" < /dev/null
