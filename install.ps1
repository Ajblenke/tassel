# Install and start the DATA 305 course assistant on Windows (PowerShell).
#
#   irm https://raw.githubusercontent.com/Ajblenke/data305-final-project/main/install.ps1 | iex
#
# or, inside a copy of the repository:  powershell -ExecutionPolicy Bypass -File install.ps1
#
# It downloads the app into %USERPROFILE%\data305-course-assistant (unless it runs inside a copy already),
# makes a Python environment in .venv with the pinned packages, asks for your OpenAI API key
# and keeps it in .env on this computer only, then starts the app and opens it in your browser.
# Running it again updates the app and keeps your key, classes and chats.
#
# Settings (environment variables): COURSE_APP_DIR, COURSE_APP_NO_START=1, COURSE_APP_PORT, COURSE_APP_REPO.

# Everything runs inside one script block, so an error or "return" never closes your PowerShell window
# when this is run with "irm ... | iex". Errors are checked by exit code, because Windows PowerShell 5.1
# would otherwise stop on pip's harmless warnings.
$ErrorActionPreference = "Continue"
& {

  $Repo = if ($env:COURSE_APP_REPO) { $env:COURSE_APP_REPO } else { "https://github.com/Ajblenke/data305-final-project.git" }
  $Zip = "https://github.com/Ajblenke/data305-final-project/archive/refs/heads/main.zip"
  $Dir = if ($env:COURSE_APP_DIR) { $env:COURSE_APP_DIR } else { Join-Path $HOME "data305-course-assistant" }
  $Port = if ($env:COURSE_APP_PORT) { $env:COURSE_APP_PORT } else { "8306" }

  function Say($text) { Write-Host "`n==> $text" -ForegroundColor Cyan }
  function Fail($text) { throw "Error: $text" }
  function Has($name) { [bool](Get-Command $name -ErrorAction SilentlyContinue) }

  # 1. The app's files.
  if ((Test-Path "webapp\server.py") -and (Test-Path "pyproject.toml")) {
    $Dir = (Get-Location).Path
    Say "Using the copy of the app in $Dir"
  } elseif ((Test-Path (Join-Path $Dir ".git")) -and (Has git)) {
    Say "Updating the app in $Dir"
    git -C $Dir pull --ff-only
    if ($LASTEXITCODE -ne 0) { Say "Could not update; keeping the version you have." }
  } elseif (Test-Path (Join-Path $Dir "webapp\server.py")) {
    Say "Using the app already in $Dir"
  } elseif (Has git) {
    Say "Downloading the app into $Dir"
    git clone --depth 1 $Repo $Dir
    if ($LASTEXITCODE -ne 0) { Fail "git clone failed." }
  } else {
    Say "Downloading the app into $Dir (git is not installed, so as an archive)"
    $tmp = Join-Path ([System.IO.Path]::GetTempPath()) ("course-app-" + [guid]::NewGuid())
    New-Item -ItemType Directory -Path $tmp | Out-Null
    Invoke-WebRequest -Uri $Zip -OutFile (Join-Path $tmp "app.zip") -UseBasicParsing
    Expand-Archive -Path (Join-Path $tmp "app.zip") -DestinationPath $tmp
    $inner = Get-ChildItem $tmp -Directory | Select-Object -First 1
    New-Item -ItemType Directory -Force -Path $Dir | Out-Null
    Copy-Item -Path (Join-Path $inner.FullName "*") -Destination $Dir -Recurse -Force
    Remove-Item -Recurse -Force $tmp
  }
  Set-Location $Dir

  # 2. Python 3.11 or newer, in .venv.
  $VenvPy = Join-Path $Dir ".venv\Scripts\python.exe"
  $Check = "import sys, venv; sys.exit(0 if sys.version_info >= (3, 11) else 1)"
  function Find-Python {
    foreach ($c in @(@("py", "-3.13"), @("py", "-3.12"), @("py", "-3.11"), @("python"), @("python3"))) {
      if (Has $c[0]) {
        $args_ = @($c | Select-Object -Skip 1) + @("-c", $Check)
        & $c[0] @args_ 2>$null | Out-Null
        if ($LASTEXITCODE -eq 0) { return ,$c }
      }
    }
    return $null
  }

  $venvOk = $false
  if (Test-Path $VenvPy) { & $VenvPy -c $Check 2>$null; $venvOk = ($LASTEXITCODE -eq 0) }
  if ($venvOk) {
    Say "Updating the packages in .venv"
    & $VenvPy -m pip install --quiet --disable-pip-version-check -e .
    if ($LASTEXITCODE -ne 0) { Fail "pip could not update the packages." }
  } else {
    $py = Find-Python
    if ($py) {
      Say "Making .venv and installing the packages (a minute or two)"
      $rest = @($py | Select-Object -Skip 1) + @("-m", "venv", ".venv")
      & $py[0] @rest
      & $VenvPy -m pip install --quiet --disable-pip-version-check -e .
      if ($LASTEXITCODE -ne 0) { Fail "pip could not install the packages." }
    } else {
      Say "No Python 3.11 or newer found, so installing uv to get one"
      if (-not (Has uv)) {
        powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
        $env:Path = "$HOME\.local\bin;$env:Path"
      }
      if (-not (Has uv)) { Fail "uv did not install. Install Python 3.11 or newer from python.org, then run this again." }
      uv venv --python 3.12 .venv
      uv pip install --python $VenvPy -e .
    }
  }
  & $VenvPy -c "import webapp.server"
  if ($LASTEXITCODE -ne 0) { Fail "The packages did not install. Scroll up for the first error." }

  # 3. The OpenAI API key, kept in .env on this computer only.
  # The same shape the setup page accepts: sk- and then letters, digits, "-" and "_", with no spaces or quotes.
  $EnvFile = Join-Path $Dir ".env"
  $Shape = '^sk-[A-Za-z0-9_-]{20,300}$'
  function Tidy($k) { return ($k -replace '[\s"'']', '') }
  $old = ""
  if (Test-Path $EnvFile) {
    $line = Get-Content $EnvFile | Where-Object { $_ -match '^OPENAI_API_KEY=' } | Select-Object -Last 1
    if ($line) { $old = Tidy ($line -replace '^OPENAI_API_KEY=', '') }
  }
  if ($old -match $Shape) {
    Say "Your OpenAI API key is already in $EnvFile"
  } else {
    if ($old) { Say "The key in $EnvFile does not look like an OpenAI API key, so paste it again" }
    else { Say "The chat needs your own OpenAI API key (https://platform.openai.com/api-keys)" }
    $key = ""
    foreach ($try in 1..3) {
      $secure = Read-Host "Paste it and press Enter (it is not shown; leave empty to type it on the page instead)" -AsSecureString
      $key = Tidy ([System.Net.NetworkCredential]::new("", $secure).Password)
      if (-not $key -or $key -match $Shape) { break }
      Write-Host "That does not look like an OpenAI API key: it starts with sk- and is one word. Try again."
      $key = ""
    }
    $lines = @()
    if (Test-Path $EnvFile) { $lines = @(Get-Content $EnvFile | Where-Object { $_ -notmatch '^OPENAI_API_KEY=' }) }
    if ($key) {
      $lines += "OPENAI_API_KEY=$key"
      Set-Content -Path $EnvFile -Value $lines -Encoding ascii
      Say "Saved the key in $EnvFile (only this computer has it)"
    } else {
      if (Test-Path $EnvFile) { Set-Content -Path $EnvFile -Value $lines -Encoding ascii }
      Say "No key yet: the page will ask for it."
    }
  }

  $Start = "cd `"$Dir`"; .venv\Scripts\python.exe -m webapp.server --port $Port"
  if ($env:COURSE_APP_NO_START -eq "1") { Say "Installed. Start it with:  $Start"; return }

  # 4. Start the app and open it.
  $Url = "http://127.0.0.1:$Port/"
  Say "Starting the course assistant at $Url (press Ctrl-C to stop it; start it again with: $Start)"
  Start-Job -ScriptBlock { param($u) Start-Sleep 3; Start-Process $u } -ArgumentList $Url | Out-Null
  & $VenvPy -m webapp.server --port $Port
}
