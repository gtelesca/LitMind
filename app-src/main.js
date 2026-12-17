const { app, BrowserWindow, BrowserView, ipcMain, dialog, shell } = require('electron');
const path = require('path');
const { spawn } = require('child_process');
const fs = require('fs');

// ── Persisted config (userData/config.json) ────────────────────────────────────
const CONFIG_PATH = path.join(app.getPath('userData'), 'config.json');

function loadConfig() {
  try {
    return JSON.parse(fs.readFileSync(CONFIG_PATH, 'utf-8'));
  } catch {
    return {};
  }
}

function saveConfig(partial) {
  const config = { ...loadConfig(), ...partial };
  fs.mkdirSync(path.dirname(CONFIG_PATH), { recursive: true });
  fs.writeFileSync(CONFIG_PATH, JSON.stringify(config, null, 2));
  return config;
}

// ── Library folder (chosen by the user on first run) ────────────────────────────
// The UI pages, vendor JS and update scripts ship with the app (bundled as an
// electron-builder extraResource) and get copied into a brand-new library folder
// the first time the user picks one — that's what lets literature_database.html
// keep using plain relative fetch()/href to its neighbors instead of IPC calls.
const TEMPLATE_DIR = app.isPackaged
  ? path.join(process.resourcesPath, 'Literature_database')
  : path.join(__dirname, '..', 'Literature_database');

// Ships bundled inside the app and gets copied next to LitMind.app on first
// launch, so it ends up in /Applications without the user having to drag it
// off the DMG separately.
const UNINSTALLER_SRC = app.isPackaged
  ? path.join(process.resourcesPath, 'Uninstall LitMind.command')
  : path.join(__dirname, '..', 'Uninstall LitMind.command');

function ensureUninstallerCopied() {
  if (!app.isPackaged) return; // no real .app bundle to sit next to in dev mode
  try {
    // process.execPath = .../LitMind.app/Contents/MacOS/LitMind
    const appBundlePath = path.resolve(process.execPath, '..', '..', '..');
    const installDir = path.dirname(appBundlePath);
    const dest = path.join(installDir, 'Uninstall LitMind.command');
    fs.copyFileSync(UNINSTALLER_SRC, dest);
    fs.chmodSync(dest, 0o755);
  } catch {
    // Not critical — e.g. installDir isn't writable. The copy in the DMG still works as a fallback.
  }
}

const CSV_HEADER = [
  'filename', 'title', 'authors', 'year', 'journal', 'article_type', 'keywords',
  'abstract', 'theoretical_frameworks', 'objectives_hypotheses',
  'methodology_findings', 'discussion_limitations', 'doi', 'citation_count',
  'references', 'apa_reference',
];

function ensureLibraryFolder(root) {
  const dbFolder = path.join(root, 'Literature_database');

  if (!fs.existsSync(dbFolder)) {
    fs.cpSync(TEMPLATE_DIR, dbFolder, { recursive: true });
  }

  const csvPath = path.join(dbFolder, 'literature_database.csv');
  if (!fs.existsSync(csvPath)) fs.writeFileSync(csvPath, CSV_HEADER.join(',') + '\n');

  const indexPath = path.join(dbFolder, 'full_text_index.json');
  if (!fs.existsSync(indexPath)) fs.writeFileSync(indexPath, '{}');

  return dbFolder;
}

async function pickFolder() {
  const result = await dialog.showOpenDialog({
    title: 'Choose your LitMind library folder',
    message: 'Pick a folder to store your articles and database (e.g. a Dropbox or iCloud folder to keep it synced).',
    properties: ['openDirectory', 'createDirectory'],
  });
  if (result.canceled || !result.filePaths.length) return null;
  return result.filePaths[0];
}

let ROOT_FOLDER, DB_FOLDER, PDF_FOLDER;

async function initLibraryFolder() {
  const config = loadConfig();
  let root = config.folderPath;
  if (!root || !fs.existsSync(root)) {
    root = await pickFolder();
    if (!root) return false;
    saveConfig({ folderPath: root });
  }
  ROOT_FOLDER = root;
  DB_FOLDER   = ensureLibraryFolder(root);
  PDF_FOLDER  = root;
  return true;
}

let mainWindow;
let pdfView;

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1400,
    height: 900,
    minWidth: 900,
    minHeight: 600,
    title: 'LitMind — AI-powered research library',
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      nodeIntegration: false,
      contextIsolation: true,
    },
  });

  mainWindow.loadFile(path.join(DB_FOLDER, 'literature_database.html'));
  mainWindow.setMenuBarVisibility(false);

  mainWindow.on('closed', () => { mainWindow = null; });
}

// ── Open PDF in popup window ──────────────────────────────────────────────────
let pdfWindow = null;

ipcMain.handle('open-pdf', (event, filename) => {
  const pdfPath = path.join(PDF_FOLDER, filename);
  if (!fs.existsSync(pdfPath)) return { error: 'PDF not found: ' + pdfPath };

  if (pdfWindow && !pdfWindow.isDestroyed()) {
    pdfWindow.loadURL('file://' + pdfPath);
    pdfWindow.focus();
    return { ok: true };
  }

  pdfWindow = new BrowserWindow({
    width: 900,
    height: 1000,
    title: filename,
    parent: mainWindow,
    webPreferences: { plugins: true },
  });

  pdfWindow.loadURL('file://' + pdfPath);
  pdfWindow.setMenuBarVisibility(false);
  pdfWindow.on('closed', () => { pdfWindow = null; });

  return { ok: true };
});

ipcMain.handle('close-pdf', () => {
  if (pdfWindow && !pdfWindow.isDestroyed()) pdfWindow.close();
});

// Builds a PATH that keeps whatever the app inherited (so it matches whichever
// python3 the user's own terminal — and therefore setup.sh's `pip install` —
// resolves to) and only appends common install locations that are missing,
// as a fallback for GUI-launched apps that inherit a stripped-down PATH.
function buildEnv(apiKey) {
  const fallbackDirs = ['/usr/bin', '/bin', '/usr/local/bin', '/opt/homebrew/bin'];
  const current = (process.env.PATH || '').split(':').filter(Boolean);
  const existing = new Set(current);
  const path = [...current, ...fallbackDirs.filter(d => !existing.has(d))].join(':');
  return { ...process.env, GEMINI_API_KEY: apiKey, PATH: path };
}

// Resolves true if `python3` itself is reachable, false if it's missing entirely
// (that one we genuinely can't fix for the user — it needs a real Python install).
function checkPythonExists(env) {
  return new Promise((resolve) => {
    const proc = spawn('python3', ['--version'], { env });
    proc.on('error', () => resolve(false));
    proc.on('close', code => resolve(code === 0));
  });
}

// Resolves true if the required packages (google-genai, pypdf) are importable.
function checkPackagesInstalled(env) {
  return new Promise((resolve) => {
    const proc = spawn('python3', ['-c', 'import google.genai, pypdf'], { env });
    proc.on('error', () => resolve(false));
    proc.on('close', code => resolve(code === 0));
  });
}

// Runs a single `pip install` attempt with the given extra args, streaming
// output to the update log so the user sees it happen live.
function runPipInstall(env, extraArgs) {
  return new Promise((resolve) => {
    const requirementsPath = path.join(DB_FOLDER, 'requirements.txt');
    const proc = spawn('python3', ['-u', '-m', 'pip', 'install', ...extraArgs, '-r', requirementsPath], { env });
    proc.stdout.on('data', d => mainWindow.webContents.send('update-log', { type: 'out', text: d.toString() }));
    proc.stderr.on('data', d => mainWindow.webContents.send('update-log', { type: 'out', text: d.toString() }));
    proc.on('error', () => resolve(false));
    proc.on('close', code => resolve(code === 0));
  });
}

// Runs the equivalent of setup.sh's pip install, streaming output to the update
// log so the user sees it happen instead of having to open a terminal themselves.
// Tries --user first (the common case); if that's rejected — e.g. inside a venv,
// where --user isn't valid — retries without it.
async function installPackages(env) {
  mainWindow.webContents.send('update-log', { type: 'step', text: 'Installing Python dependencies (first run only)…' });
  if (await runPipInstall(env, ['--user'])) return true;
  mainWindow.webContents.send('update-log', { type: 'out', text: '\n--user install failed, retrying without it…\n' });
  return runPipInstall(env, []);
}

// ── Run update script ─────────────────────────────────────────────────────────
ipcMain.handle('run-update', async (event, { scope, apiKey }) => {
  if (apiKey) saveConfig({ geminiApiKey: apiKey });

  const scriptPath   = path.join(DB_FOLDER, 'process_articles.py');
  const dupePath     = path.join(DB_FOLDER, 'check_duplicates.py');
  const enrichPath   = path.join(DB_FOLDER, 'enrich_citations.py');
  const fulltextPath = path.join(DB_FOLDER, 'build_fulltext_index.py');
  const env = buildEnv(apiKey);
  const folderArgs = ['--folder', ROOT_FOLDER];

  const pythonExists = await checkPythonExists(env);
  if (!pythonExists) {
    mainWindow.webContents.send('update-log', {
      type: 'err',
      text: '\n✗ Python 3 not found.\n\n' +
            'LitMind needs Python 3 to run the update pipeline. Install it from\n' +
            'https://www.python.org/downloads/ (or "brew install python3"), then try Update again.\n',
    });
    return { error: 'python3 not found' };
  }

  // Python itself is present — if the packages are missing, install them
  // automatically instead of sending the user to a terminal.
  if (!(await checkPackagesInstalled(env))) {
    const installed = await installPackages(env);
    if (!installed || !(await checkPackagesInstalled(env))) {
      mainWindow.webContents.send('update-log', {
        type: 'err',
        text: '\n✗ Could not install the required Python packages automatically.\n\n' +
              `Open a terminal, go to "${DB_FOLDER}" and run:\n` +
              '  ./setup.sh\n\n' +
              'Then try Update again.\n',
      });
      return { error: 'package install failed' };
    }
    mainWindow.webContents.send('update-log', { type: 'out', text: '✓ Dependencies installed.\n\n' });
  }

  return new Promise((resolve) => {
    // -u = unbuffered stdout/stderr, so log lines stream to the UI as they're
    // printed instead of arriving all at once when Python's pipe buffer flushes.
    // Which steps run depends on scope:
    //   'new'        — process new PDFs, check duplicates, fetch citations for the
    //                  new ones only, extend the full-text index.
    //   'citations'  — just refresh all citations, nothing else.
    //   'duplicates' — just the duplicate check, nothing else.
    //   'full'       — everything, citations refreshed for all articles.
    const scansForNewArticles = scope === 'new' || scope === 'full';
    const steps = [];
    if (scansForNewArticles) {
      steps.push({ label: 'Processing new articles…', cmd: 'python3', args: ['-u', scriptPath, ...folderArgs] });
    }
    if (scansForNewArticles || scope === 'duplicates') {
      steps.push({ label: 'Checking for duplicates…', cmd: 'python3', args: ['-u', dupePath, ...folderArgs], allowCode2: true });
    }
    if (scope === 'citations' || scansForNewArticles) {
      const full = scope === 'citations' || scope === 'full';
      steps.push({ label: 'Fetching citations…', cmd: 'python3', args: full ? ['-u', enrichPath, '--full', ...folderArgs] : ['-u', enrichPath, ...folderArgs] });
    }
    if (scansForNewArticles) {
      steps.push({ label: 'Building full-text index…', cmd: 'python3', args: ['-u', fulltextPath, ...folderArgs] });
    }

    let stepIdx = 0;
    const stepReports = [];
    let currentProc = null;
    let aborted = false;

    // Cancel button: kills whatever's running right now, or — if we're paused
    // waiting on the duplicates dialog — resolves immediately since there's
    // no process left to kill.
    function onAbortRequested() {
      aborted = true;
      if (currentProc) currentProc.kill();
      else finish({ aborted: true });
    }
    ipcMain.on('abort-update', onAbortRequested);

    function finish(result) {
      ipcMain.removeListener('abort-update', onAbortRequested);
      resolve(result);
    }

    function runStep() {
      if (aborted) { finish({ aborted: true }); return; }
      if (stepIdx >= steps.length) {
        if (stepReports.length) {
          mainWindow.webContents.send('update-log', { type: 'summary', reports: stepReports });
        }
        finish({ done: true });
        return;
      }
      const step = steps[stepIdx++];
      mainWindow.webContents.send('update-log', { type: 'step', text: step.label });
      currentProc = spawn(step.cmd, step.args, { env, cwd: DB_FOLDER });

      // Accumulate stdout to detect DUPLICATES_JSON / REPORT_JSON lines
      let stdoutBuf = '';
      currentProc.stdout.on('data', d => {
        const text = d.toString();
        stdoutBuf += text;
        mainWindow.webContents.send('update-log', { type: 'out', text });
      });
      currentProc.stderr.on('data', d => {
        const text = d.toString();
        // Filter out noisy Python version warnings
        if (text.includes('FutureWarning') || text.includes('NotOpenSSLWarning') ||
            text.includes('warnings.warn') || text.includes('eol_message') ||
            text.includes('DeprecationWarning')) return;
        mainWindow.webContents.send('update-log', { type: 'err', text });
      });
      currentProc.on('close', code => {
        currentProc = null;
        if (aborted) { finish({ aborted: true }); return; }
        // Exit code 2 from check_duplicates means duplicates found — ask user
        if (step.allowCode2 && code === 2) {
          const jsonLine = stdoutBuf.split('\n').find(l => l.startsWith('DUPLICATES_JSON:'));
          let dupes = [];
          if (jsonLine) {
            try { dupes = JSON.parse(jsonLine.slice('DUPLICATES_JSON:'.length)); } catch {}
          }
          mainWindow.webContents.send('update-log', { type: 'duplicates', dupes });
          // Pause: renderer will call 'resume-update' (abort is already handled by onAbortRequested above)
          ipcMain.once('resume-update', () => runStep());
          return;
        }
        const reportLine = stdoutBuf.split('\n').find(l => l.startsWith('REPORT_JSON:'));
        if (reportLine) {
          try { stepReports.push(JSON.parse(reportLine.slice('REPORT_JSON:'.length))); } catch {}
        }
        if (code !== 0 && code !== null) {
          mainWindow.webContents.send('update-log', { type: 'err', text: `\nProcess exited with code ${code}\n` });
        }
        runStep();
      });
    }
    runStep();
  });
});

ipcMain.handle('get-api-key', () => loadConfig().geminiApiKey || process.env.GEMINI_API_KEY || '');
ipcMain.handle('set-api-key', (event, apiKey) => { saveConfig({ geminiApiKey: apiKey }); });
ipcMain.handle('get-db-folder', () => DB_FOLDER);

// ── Resolve one file from a duplicate group (moves the PDF, never deletes it) ──
ipcMain.handle('remove-duplicate', (event, { filename, groupType, groupKey }) => {
  return new Promise((resolve) => {
    const scriptPath = path.join(DB_FOLDER, 'remove_duplicate.py');
    const env = buildEnv('');
    const args = ['-u', scriptPath, '--folder', ROOT_FOLDER, '--filename', filename,
                  '--group-type', groupType || '', '--group-key', groupKey || ''];
    const proc = spawn('python3', args, { env, cwd: DB_FOLDER });
    let stdoutBuf = '', stderrBuf = '';
    proc.stdout.on('data', d => stdoutBuf += d.toString());
    proc.stderr.on('data', d => stderrBuf += d.toString());
    proc.on('error', (e) => resolve({ error: e.message }));
    proc.on('close', () => {
      const line = stdoutBuf.split('\n').find(l => l.startsWith('RESULT_JSON:'));
      if (line) {
        try {
          const result = JSON.parse(line.slice('RESULT_JSON:'.length));
          if (result.ok) {
            fulltextCache = null; // full_text_index.json just changed on disk
            resolve({ ok: true, movedTo: result.moved_to });
            return;
          }
          resolve({ error: result.error || 'Unknown error' });
          return;
        } catch {}
      }
      resolve({ error: stderrBuf || 'remove_duplicate.py produced no result' });
    });
  });
});

// ── Full-text index (cached after first load) ──────────────────────────────────
let fulltextCache = null;
ipcMain.handle('get-fulltext', async (event, filenames) => {
  if (!fulltextCache) {
    const indexPath = path.join(DB_FOLDER, 'full_text_index.json');
    if (!fs.existsSync(indexPath)) return { error: 'Full-text index not found.' };
    try {
      fulltextCache = JSON.parse(fs.readFileSync(indexPath, 'utf-8'));
    } catch (e) {
      return { error: 'Failed to load full-text index: ' + e.message };
    }
  }
  const result = {};
  for (const f of filenames) {
    const entry = fulltextCache[f] || fulltextCache[f.toLowerCase()];
    if (entry && entry.status === 'ok' && entry.text) result[f] = entry.text;
  }
  return result;
});

// ── Libraries (user-curated tags/collections: Mine, Read, Favorite + custom) ────
const DEFAULT_LIBRARIES = {
  mine:     { label: 'My publications', icon: '👤', system: true, files: [] },
  read:     { label: 'Read',     icon: '✓',  system: true, files: [] },
  favorite: { label: 'Favorite', icon: '⭐', system: true, files: [] },
};

ipcMain.handle('get-libraries', () => {
  const libPath = path.join(DB_FOLDER, 'libraries.json');
  if (!fs.existsSync(libPath)) return DEFAULT_LIBRARIES;
  try {
    return JSON.parse(fs.readFileSync(libPath, 'utf-8'));
  } catch {
    return DEFAULT_LIBRARIES;
  }
});

ipcMain.handle('save-libraries', (event, data) => {
  const libPath = path.join(DB_FOLDER, 'libraries.json');
  fs.writeFileSync(libPath, JSON.stringify(data, null, 2));
  return { ok: true };
});

// ── Gemini chat (Assistant) ────────────────────────────────────────────────────
ipcMain.handle('gemini-chat', async (event, { apiKey, contents, systemInstruction, timeoutMs }) => {
  const key = apiKey || loadConfig().geminiApiKey || process.env.GEMINI_API_KEY;
  if (!key) return { error: 'Nessuna API key Gemini configurata.' };

  const url = `https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent?key=${encodeURIComponent(key)}`;
  const body = {
    contents,
    ...(systemInstruction ? { systemInstruction: { parts: [{ text: systemInstruction }] } } : {}),
    // Disable "thinking" — for this RAG-style lookup it's unnecessary and can
    // add a very long (sometimes minutes-long) delay with a large context.
    generationConfig: { thinkingConfig: { thinkingBudget: 0 } },
  };

  const effectiveTimeout = timeoutMs || 60000;
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), effectiveTimeout);

  try {
    const res = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
      signal: controller.signal,
    });
    const data = await res.json();
    if (!res.ok) {
      return { error: data?.error?.message || `HTTP ${res.status}` };
    }
    const text = data?.candidates?.[0]?.content?.parts?.map(p => p.text || '').join('') || '';
    if (!text) return { error: 'Empty response from the model. Raw response: ' + JSON.stringify(data).slice(0, 300) };
    return { text };
  } catch (e) {
    if (e.name === 'AbortError') return { error: `Request timed out after ${Math.round(effectiveTimeout / 1000)}s.` };
    return { error: e.message || String(e) };
  } finally {
    clearTimeout(timeout);
  }
});

app.whenReady().then(async () => {
  ensureUninstallerCopied();
  const ok = await initLibraryFolder();
  if (!ok) { app.quit(); return; }
  createWindow();
});
app.on('window-all-closed', () => { if (process.platform !== 'darwin') app.quit(); });
app.on('activate', async () => {
  if (!mainWindow) {
    const ok = await initLibraryFolder();
    if (ok) createWindow();
  }
});
