# ButterCode VS Code Extension (Simple UI)

This folder contains a lightweight VS Code extension that provides a simple chat-like interface for the ButterCode backend.

## Features

- Open ButterCode from the Activity Bar as a dedicated sidebar view.
- Ask questions using the active file context and selected text.
- Stream backend responses from `/api/v1/ask`.
- Check backend health (`/health`) from inside the panel.
- Start backend in a VS Code terminal.

## Prerequisites

1. ButterCode backend installed and configured.
2. Backend command available in your shell (`buttercode`).
3. Backend running at `http://127.0.0.1:8765` or a custom URL.

## Run In Extension Development Host

1. Open this folder in VS Code:
   - `buttercode-vscode`
2. Press `F5` to start an Extension Development Host.
3. In the new VS Code window, click the **ButterCode** icon in the Activity Bar.
4. Use the **Assistant** sidebar view to ask prompts.

## Configuration

- `buttercode.backendUrl`
  - Base URL of backend. Default: `http://127.0.0.1:8765`
- `buttercode.sendFullFileContent`
  - Include full active file text in ask payload. Default: `false`

## Commands

- `ButterCode: Focus Sidebar`
- `ButterCode: Check Backend`
- `ButterCode: Start Backend`
