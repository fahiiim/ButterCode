const fs = require("fs");
const path = require("path");
const vscode = require("vscode");

const SIDEBAR_CONTAINER_ID = "buttercodeSidebar";
const SIDEBAR_VIEW_ID = "buttercode.sidebarView";

class ButterCodeSidebarProvider {
  constructor(context) {
    this.context = context;
    this.view = undefined;
  }

  resolveWebviewView(webviewView) {
    this.view = webviewView;
    webviewView.webview.options = {
      enableScripts: true,
    };
    webviewView.webview.html = getWebviewHtml(webviewView.webview);

    webviewView.webview.onDidReceiveMessage(
      async (message) => {
        if (!message || typeof message.type !== "string") {
          return;
        }

        if (message.type === "ask") {
          await this.handleAskMessage(String(message.prompt || ""));
          return;
        }

        if (message.type === "checkBackend") {
          await this.runHealthCheck({ showMessage: false, postToView: true });
          return;
        }

        if (message.type === "startBackend") {
          this.startBackendInTerminal();
        }
      },
      undefined,
      this.context.subscriptions
    );

    webviewView.onDidDispose(
      () => {
        this.view = undefined;
      },
      null,
      this.context.subscriptions
    );
  }

  async reveal() {
    await vscode.commands.executeCommand(`workbench.view.extension.${SIDEBAR_CONTAINER_ID}`);
    await vscode.commands.executeCommand(`${SIDEBAR_VIEW_ID}.focus`);
  }

  postMessage(payload) {
    if (!this.view) {
      return;
    }

    this.view.webview.postMessage(payload);
  }

  async handleAskMessage(prompt) {
    const cleanedPrompt = prompt.trim();
    if (!cleanedPrompt) {
      this.postMessage({
        type: "responseError",
        message: "Please enter a prompt.",
      });
      return;
    }

    this.postMessage({ type: "responseStart" });
    this.postMessage({
      type: "status",
      message: "Streaming response...",
    });

    const editor = vscode.window.activeTextEditor;
    const config = vscode.workspace.getConfiguration("buttercode");
    const includeFullFile = Boolean(config.get("sendFullFileContent", false));

    const requestPayload = {
      message: cleanedPrompt,
      file_path: editor ? editor.document.uri.fsPath : "",
      file_content: includeFullFile && editor ? editor.document.getText() : "",
      selected_text: editor ? editor.document.getText(editor.selection) : "",
      cursor_line: editor ? editor.selection.active.line + 1 : null,
    };

    try {
      await streamAskResponse(getBackendUrl(), requestPayload, (eventPayload) => {
        if (!eventPayload || typeof eventPayload.type !== "string") {
          return;
        }

        if (eventPayload.type === "chunk") {
          this.postMessage({
            type: "responseChunk",
            chunk: String(eventPayload.content || ""),
          });
          return;
        }

        if (eventPayload.type === "done") {
          this.postMessage({ type: "responseDone" });
          this.postMessage({ type: "status", message: "Ready" });
          return;
        }

        if (eventPayload.type === "error") {
          this.postMessage({
            type: "responseError",
            message: String(eventPayload.message || "Backend error."),
          });
        }
      });
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error);
      this.postMessage({
        type: "responseError",
        message,
      });
      this.postMessage({
        type: "status",
        message: "Request failed",
      });
    }
  }

  async runHealthCheck({ showMessage, postToView }) {
    const backendUrl = getBackendUrl();

    try {
      if (typeof fetch !== "function") {
        throw new Error("Fetch is not available in this VS Code runtime.");
      }

      const response = await fetch(`${backendUrl}/health`);
      if (!response.ok) {
        throw new Error(`Backend returned ${response.status} ${response.statusText}`);
      }

      const health = await response.json();
      const message = `Connected: ${health.provider}/${health.model} (${health.version})`;

      if (showMessage) {
        vscode.window.showInformationMessage(message);
      }

      if (postToView) {
        this.postMessage({ type: "backendHealth", ok: true, message });
        this.postMessage({ type: "status", message });
      }

      return health;
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error);
      const composed = `ButterCode backend is unreachable: ${message}`;

      if (showMessage) {
        vscode.window.showErrorMessage(composed);
      }

      if (postToView) {
        this.postMessage({ type: "backendHealth", ok: false, message: composed });
        this.postMessage({ type: "status", message: composed });
      }

      return null;
    }
  }

  startBackendInTerminal() {
    const terminal = vscode.window.createTerminal({
      name: "ButterCode Backend",
      cwd: resolveBackendCwd(),
    });

    terminal.show(true);
    terminal.sendText("buttercode start");

    this.postMessage({
      type: "status",
      message: "Started backend command in terminal.",
    });
  }
}

function activate(context) {
  const provider = new ButterCodeSidebarProvider(context);

  context.subscriptions.push(
    vscode.window.registerWebviewViewProvider(SIDEBAR_VIEW_ID, provider, {
      webviewOptions: {
        retainContextWhenHidden: true,
      },
    }),
    vscode.commands.registerCommand("buttercode.openAssistant", async () => {
      await provider.reveal();
    }),
    vscode.commands.registerCommand("buttercode.checkBackend", async () => {
      await provider.runHealthCheck({ showMessage: true, postToView: true });
    }),
    vscode.commands.registerCommand("buttercode.startBackend", () => {
      provider.startBackendInTerminal();
    })
  );
}

function deactivate() {}

async function streamAskResponse(backendUrl, requestPayload, onEvent) {
  if (typeof fetch !== "function") {
    throw new Error("Fetch is not available in this VS Code runtime.");
  }

  const response = await fetch(`${backendUrl}/api/v1/ask`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(requestPayload),
  });

  if (!response.ok) {
    const details = await response.text();
    throw new Error(`Backend returned ${response.status}: ${details || response.statusText}`);
  }

  if (!response.body) {
    throw new Error("No response stream returned from backend.");
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let doneEventSeen = false;

  while (true) {
    const { done, value } = await reader.read();
    if (done) {
      break;
    }

    buffer += decoder.decode(value, { stream: true });
    const segments = buffer.split("\n\n");
    buffer = segments.pop() || "";

    for (const segment of segments) {
      doneEventSeen = dispatchSseSegment(segment, onEvent) || doneEventSeen;
    }
  }

  if (buffer.trim()) {
    doneEventSeen = dispatchSseSegment(buffer, onEvent) || doneEventSeen;
  }

  if (!doneEventSeen) {
    onEvent({ type: "done", content: "" });
  }
}

function dispatchSseSegment(segment, onEvent) {
  let doneEventSeen = false;
  const lines = segment.split(/\r?\n/);

  for (const line of lines) {
    const trimmed = line.trim();
    if (!trimmed || !trimmed.startsWith("data:")) {
      continue;
    }

    const jsonText = trimmed.slice(5).trim();
    if (!jsonText) {
      continue;
    }

    try {
      const payload = JSON.parse(jsonText);
      onEvent(payload);
      if (payload && payload.type === "done") {
        doneEventSeen = true;
      }
    } catch {
      // Ignore malformed chunks to keep the stream resilient.
    }
  }

  return doneEventSeen;
}

function resolveBackendCwd() {
  const folders = vscode.workspace.workspaceFolders || [];

  for (const folder of folders) {
    const rootPath = folder.uri.fsPath;
    const nestedBackend = path.join(rootPath, "buttercode-backend");

    if (fs.existsSync(path.join(nestedBackend, "pyproject.toml"))) {
      return nestedBackend;
    }

    if (
      fs.existsSync(path.join(rootPath, "pyproject.toml")) &&
      fs.existsSync(path.join(rootPath, "buttercode"))
    ) {
      return rootPath;
    }
  }

  return folders.length > 0 ? folders[0].uri.fsPath : undefined;
}

function getBackendUrl() {
  const config = vscode.workspace.getConfiguration("buttercode");
  const raw = String(config.get("backendUrl", "http://127.0.0.1:8765")).trim();
  return raw.replace(/\/+$/, "");
}

function getWebviewHtml(webview) {
  const nonce = createNonce();

  return `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src ${webview.cspSource} 'unsafe-inline'; script-src 'nonce-${nonce}';" />
  <title>ButterCode Assistant</title>
  <style>
    :root {
      --surface-1: var(--vscode-editor-background);
      --surface-2: var(--vscode-sideBar-background);
      --border: var(--vscode-panel-border);
      --text: var(--vscode-editor-foreground);
      --muted: var(--vscode-descriptionForeground);
      --accent: var(--vscode-button-background);
      --accent-text: var(--vscode-button-foreground);
      --danger: var(--vscode-errorForeground);
    }

    body {
      margin: 0;
      color: var(--text);
      background: var(--surface-1);
      font-family: "Segoe UI", sans-serif;
    }

    .app {
      padding: 10px;
      display: grid;
      gap: 10px;
    }

    .title {
      margin: 0;
      font-size: 16px;
      font-weight: 700;
    }

    .subtitle {
      margin: 4px 0 0;
      color: var(--muted);
      font-size: 12px;
    }

    .card {
      background: var(--surface-2);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 10px;
    }

    .label {
      display: block;
      margin-bottom: 8px;
      font-weight: 600;
      font-size: 12px;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      color: var(--muted);
    }

    textarea {
      width: 100%;
      min-height: 96px;
      box-sizing: border-box;
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 10px;
      background: var(--surface-1);
      color: var(--text);
      resize: vertical;
      line-height: 1.45;
    }

    .actions {
      margin-top: 10px;
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
    }

    button {
      border: 1px solid transparent;
      border-radius: 8px;
      padding: 8px 12px;
      cursor: pointer;
      color: var(--accent-text);
      background: var(--accent);
      font-weight: 600;
    }

    button.secondary {
      background: transparent;
      border-color: var(--border);
      color: var(--text);
    }

    button:disabled {
      opacity: 0.6;
      cursor: not-allowed;
    }

    #status {
      margin-top: 10px;
      font-size: 12px;
      color: var(--muted);
      word-break: break-word;
    }

    pre {
      margin: 0;
      white-space: pre-wrap;
      word-break: break-word;
      background: var(--surface-1);
      border: 1px solid var(--border);
      border-radius: 8px;
      min-height: 180px;
      max-height: 48vh;
      overflow: auto;
      padding: 10px;
      line-height: 1.5;
      font-family: Consolas, "Courier New", monospace;
      font-size: 13px;
    }

    .error {
      color: var(--danger);
    }
  </style>
</head>
<body>
  <main class="app">
    <header>
      <h1 class="title">ButterCode Assistant</h1>
      <p class="subtitle">Use Ctrl/Cmd+Enter to ask with active file context.</p>
    </header>

    <section class="card">
      <label class="label" for="prompt">Prompt</label>
      <textarea id="prompt" placeholder="Ask a coding question or request a change..."></textarea>
      <div class="actions">
        <button id="askBtn">Ask</button>
        <button id="checkBtn" class="secondary">Check Backend</button>
        <button id="startBtn" class="secondary">Start Backend</button>
        <button id="clearBtn" class="secondary">Clear Output</button>
      </div>
      <div id="status">Ready</div>
    </section>

    <section class="card">
      <label class="label" for="response">Response</label>
      <pre id="response"></pre>
    </section>
  </main>

  <script nonce="${nonce}">
    const vscode = acquireVsCodeApi();

    const promptInput = document.getElementById("prompt");
    const askBtn = document.getElementById("askBtn");
    const checkBtn = document.getElementById("checkBtn");
    const startBtn = document.getElementById("startBtn");
    const clearBtn = document.getElementById("clearBtn");
    const responseBox = document.getElementById("response");
    const statusEl = document.getElementById("status");

    let responseText = "";
    let busy = false;

    function setBusy(nextBusy) {
      busy = nextBusy;
      askBtn.disabled = nextBusy;
    }

    function setStatus(text, isError = false) {
      statusEl.textContent = text;
      statusEl.classList.toggle("error", isError);
    }

    function sendAsk() {
      if (busy) {
        return;
      }

      const prompt = promptInput.value.trim();
      if (!prompt) {
        setStatus("Please enter a prompt.", true);
        return;
      }

      responseText = "";
      responseBox.textContent = "";
      setBusy(true);
      setStatus("Sending request...");
      vscode.postMessage({ type: "ask", prompt });
    }

    askBtn.addEventListener("click", sendAsk);
    checkBtn.addEventListener("click", () => {
      vscode.postMessage({ type: "checkBackend" });
    });
    startBtn.addEventListener("click", () => {
      vscode.postMessage({ type: "startBackend" });
    });
    clearBtn.addEventListener("click", () => {
      responseText = "";
      responseBox.textContent = "";
      setStatus("Cleared output.");
    });

    promptInput.addEventListener("keydown", (event) => {
      if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
        event.preventDefault();
        sendAsk();
      }
    });

    window.addEventListener("message", (event) => {
      const message = event.data || {};

      if (message.type === "status") {
        setStatus(String(message.message || "Ready"), false);
        return;
      }

      if (message.type === "responseStart") {
        responseText = "";
        responseBox.textContent = "";
        setBusy(true);
        setStatus("Streaming response...");
        return;
      }

      if (message.type === "responseChunk") {
        responseText += String(message.chunk || "");
        responseBox.textContent = responseText;
        responseBox.scrollTop = responseBox.scrollHeight;
        return;
      }

      if (message.type === "responseDone") {
        setBusy(false);
        setStatus("Done");
        return;
      }

      if (message.type === "responseError") {
        setBusy(false);
        const errorText = String(message.message || "Unknown error.");
        if (responseText) {
          responseText += "\n\n";
        }
        responseText += "[Error] " + errorText;
        responseBox.textContent = responseText;
        setStatus(errorText, true);
        return;
      }

      if (message.type === "backendHealth") {
        setStatus(String(message.message || "Health check finished."), !message.ok);
      }
    });
  </script>
</body>
</html>`;
}

function createNonce() {
  const alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789";
  let nonce = "";
  for (let index = 0; index < 32; index += 1) {
    nonce += alphabet.charAt(Math.floor(Math.random() * alphabet.length));
  }
  return nonce;
}

module.exports = {
  activate,
  deactivate,
};
