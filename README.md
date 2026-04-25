# Total Recall (Gemini CLI Edition)

Persistent, semantic search and long-term memory for your Gemini CLI conversation history. 

"Total Recall" is a zero-knowledge, encrypted memory system that indexes your past interactions and allows you to query them using natural language. It is designed to be 100% schema-compatible with the original [Total Recall for Claude Code](https://github.com/aguywithcode/total-recall).

## 🚀 Features

- **Semantic Search (`/recall`)**: Find relevant past conversations using natural language queries.
- **Where Were We (`/www`)**: Instantly retrieve and summarize the last 10 messages from your current project.
- **Zero-Knowledge Architecture**: Every message chunk and project tag is encrypted locally using **AES-256-GCM** before being stored. The raw text never touches your database in plaintext.
- **High Performance**: Built on **APSW** and **`sqlite-vec`**, providing sub-millisecond vector retrieval even for massive databases.
- **Shared Enclave**: Stores your Master Key in the OS-native keychain (macOS Keychain / Windows Credential Manager) for a seamless, password-free daily experience.
- **Cross-Tool Synergy**: Uses the same schema as the Claude version, allowing you to build a unified knowledge graph across all your AI tools.

## 📦 Installation

### 1. Install through Gemini CLI
The easiest way to install Total Recall is directly through the Gemini CLI:
```bash
gemini extensions install https://github.com/aguywithcode/total-recall-gemini
```

### 2. Install Python dependencies
The extension requires several Python libraries for encryption and vector search:
```bash
pip install apsw sqlite-vec sentence-transformers cryptography keyring mnemonic numpy
```

---

### Alternative: Manual Installation (for development)
If you want to contribute to the project, clone it locally and link it:
```bash
git clone https://github.com/aguywithcode/total-recall-gemini.git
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
Type `/www` to see the context of your most recent work in the current directory:
```text
/www
```

### Background Ingestion
The extension automatically indexes new messages in the background using Gemini CLI hooks (`SessionEnd` and `PreCompress`). No manual sync or cron jobs are required.

## 🔐 Security & Privacy

### Wrapped Key Model
- **Master Key (MK)**: A random 256-bit key generated during setup that encrypts all your data.
- **Master Password**: Used to "wrap" the MK. You are prompted for this once to unlock the session.
- **Recovery Phrase (BIP39)**: A 12-word phrase generated during setup. This is the **only** way to recover your data if you forget your Master Password.
- **Keychain Storage**: Once unlocked, the MK is stored in your system's secure enclave for seamless access.

### Vector Rotation (Future Hosted Version)
The architecture includes support for a **Rotation Matrix**. In future hosted versions, vectors can be rotated by a secret local matrix before being synced, allowing the server to perform similarity searches without ever knowing the semantic content of your vectors.

## 📄 License
MIT
x