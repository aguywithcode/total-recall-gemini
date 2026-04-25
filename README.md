# Total Recall (Gemini CLI Edition)

> **Weaving long-term memory and semantic intelligence into the Gemini CLI.**

![Synaptic Weave Utility](https://img.shields.io/badge/Synaptic%20Weave-Utility-blue?style=for-the-badge)
![Zero Knowledge](https://img.shields.io/badge/Zero-Knowledge-green?style=for-the-badge)

"Total Recall" is a privacy-first, zero-knowledge memory system for your Gemini CLI conversation history. It indexes your past interactions using high-performance semantic search, allowing you to build a persistent "Tapestry" of knowledge across all your AI tools.

---

## 🚀 Features

- **Semantic Search (`/recall`)**: Find relevant past conversations using natural language queries.
- **Where Were We (`/www`)**: Instantly retrieve and summarize the last 10 messages from your current project.
- **Zero-Knowledge Architecture**: Every message chunk and project tag is encrypted locally using **AES-256-GCM** before being stored.
- **High Performance**: Built on **APSW** and **`sqlite-vec`**, providing sub-millisecond vector retrieval for massive databases.
- **Shared Enclave**: Stores your Master Key in the OS-native keychain for a seamless, password-free daily experience.
- **Cross-Tool Synergy**: 100% schema-compatible with the [Claude Code version](https://github.com/aguywithcode/total-recall).

## 📦 Installation

### 1. Install through Gemini CLI
```bash
gemini extensions install https://github.com/synaptic-weave/total-recall-gemini
```

### 2. Automatic Dependency Setup
Total Recall includes a "Lazy Bootstrapper." On its first run (when you first type `/recall` or `/www`), the extension will automatically check for and install all required Python libraries via pip. No manual installation is required.

---

### Alternative: Manual Installation (for development)
```bash
git clone https://github.com/synaptic-weave/total-recall-gemini.git
cd total-recall-gemini
pip install -r requirements.txt
gemini extensions link .
```

## 🛠 Usage

### Search your history
Type `/recall` followed by your question or a keyword:
```text
/recall how did we solve the auth bug in the banking app?
```

### Catch up on a project
Type `/www` to see the context of your most recent work:
```text
/www
```

## 🔐 Security & Privacy

### Wrapped Key Model
- **Master Key (MK)**: A random 256-bit key that encrypts all your data.
- **Master Password**: Used to "wrap" the MK. You are prompted for this once to unlock the session.
- **Recovery Phrase (BIP39)**: A 12-word phrase generated during setup. This is the **only** way to recover your data.
- **Keychain Storage**: The MK is stored in your system's secure enclave for seamless access.

## 📄 License
MIT

---
*A Synaptic Weave Utility*
