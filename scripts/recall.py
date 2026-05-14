import os
import sys
import subprocess

def check_and_install_dependencies():
    required_packages = [
        "apsw", "sqlite-vec", "sentence-transformers", 
        "cryptography", "keyring", "mnemonic", "numpy", "mcp"
    ]
    missing = []
    for pkg in required_packages:
        import_name = pkg.replace("-", "_")
        try:
            __import__(import_name)
        except ImportError:
            missing.append(pkg)
    
    if missing:
        print(f"\n--- TOTAL RECALL: FIRST-TIME SETUP ---")
        print(f"Missing libraries: {', '.join(missing)}")
        print("Installing dependencies via pip... (this will only happen once)")
        try:
            subprocess.check_call([sys.executable, "-m", "pip", "install", *missing])
            print("Setup complete! Resuming command...\n")
        except subprocess.CalledProcessError as e:
            print(f"Error during setup: {e}")
            sys.exit(1)

# Run dependency check before anything else
if __name__ == "__main__":
    check_and_install_dependencies()

import json
import base64
import getpass
import logging
import numpy as np
import apsw
import sqlite_vec

# Aggressively silence HuggingFace / Transformers noise
os.environ["TOKENIZERS_PARALLELISM"] = "false"
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
os.environ["HF_HUB_OFFLINE"] = "0"

import keyring
from mnemonic import Mnemonic
from datetime import datetime, timezone
from sentence_transformers import SentenceTransformer
import hashlib
import glob

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.argon2 import Argon2id

# Silence logging
logging.getLogger("sentence_transformers").setLevel(logging.ERROR)
logging.getLogger("transformers").setLevel(logging.ERROR)
logging.getLogger("huggingface_hub").setLevel(logging.ERROR)
logging.captureWarnings(True)

DB_PATH = os.path.expanduser("~/.gemini/total_recall.db")
VAULT_SERVICE = "total-recall-shared-vault"
VAULT_ACCOUNT = "master-key-bundle"
SEAMLESS_ACCOUNT = "seamless-master-key"

def get_connection():
    """Create an APSW connection with sqlite-vec loaded."""
    conn = apsw.Connection(DB_PATH)
    # Enable extension loading (Required by APSW for security)
    conn.enable_load_extension(True)
    # PR Fix: Explicitly load extension using the package helper
    sqlite_vec.load(conn)
    return conn

def get_master_key():
    """Retrieve the master key from the keychain or initialize it."""
    raw_key_hex = keyring.get_password(VAULT_SERVICE, SEAMLESS_ACCOUNT)
    if raw_key_hex:
        return bytes.fromhex(raw_key_hex)

    bundle_json = keyring.get_password(VAULT_SERVICE, VAULT_ACCOUNT)
    
    if bundle_json:
        print("\n--- UNLOCKING TOTAL RECALL ---")
        password = getpass.getpass("Enter Master Password: ")
        try:
            bundle = json.loads(bundle_json)
            salt = base64.b64decode(bundle['salt'])
            kdf = Argon2id(salt=salt, length=32, iterations=2, memory_cost=65536, lanes=4)
            kek = kdf.derive(password.encode())
            
            aesgcm = AESGCM(kek)
            wrapped_key = base64.b64decode(bundle['wrapped_key'])
            nonce = base64.b64decode(bundle['nonce'])
            
            mk_bytes = aesgcm.decrypt(nonce, wrapped_key, None)
            keyring.set_password(VAULT_SERVICE, SEAMLESS_ACCOUNT, mk_bytes.hex())
            return mk_bytes
        except Exception as e:
            print(f"Error unlocking vault: {e}")
            sys.exit(1)
    else:
        print("Initializing Total Recall for the first time...")
        password = getpass.getpass("Create a Master Password: ")
        confirm = getpass.getpass("Confirm Master Password: ")
        if password != confirm:
            print("Passwords do not match.")
            sys.exit(1)
            
        mk_bytes = os.urandom(32)
        mnemo = Mnemonic("english")
        recovery_phrase = mnemo.to_mnemonic(mk_bytes)
        rotation_matrix = np.eye(384).tolist()
        
        salt = os.urandom(16)
        kdf = Argon2id(salt=salt, length=32, iterations=2, memory_cost=65536, lanes=4)
        kek = kdf.derive(password.encode())
        
        aesgcm = AESGCM(kek)
        nonce = os.urandom(12)
        wrapped_key = aesgcm.encrypt(nonce, mk_bytes, None)
        
        bundle = {
            "wrapped_key": base64.b64encode(wrapped_key).decode(),
            "nonce": base64.b64encode(nonce).decode(),
            "salt": base64.b64encode(salt).decode(),
            "rotation_matrix": base64.b64encode(json.dumps(rotation_matrix).encode()).decode()
        }
        
        keyring.set_password(VAULT_SERVICE, VAULT_ACCOUNT, json.dumps(bundle))
        print("\n!!! IMPORTANT: YOUR RECOVERY PHRASE !!!")
        print(f"\n{recovery_phrase}\n")
        input("Press Enter once you have saved your phrase...")
        return mk_bytes

def encrypt_text(text, master_key):
    aesgcm = AESGCM(master_key)
    nonce = os.urandom(12)
    ciphertext = aesgcm.encrypt(nonce, text.encode(), None)
    return ciphertext, nonce

def decrypt_text(encrypted_blob, nonce, master_key):
    aesgcm = AESGCM(master_key)
    return aesgcm.decrypt(nonce, encrypted_blob, None).decode()

def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute('CREATE TABLE IF NOT EXISTS sessions (session_id TEXT PRIMARY KEY, source_file TEXT, ingested_at TEXT, message_count INTEGER, project TEXT DEFAULT "global");')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS chunks (
            id TEXT PRIMARY KEY, session_id TEXT, parent_id TEXT, is_sidechain INTEGER DEFAULT 0,
            timestamp TEXT, role TEXT, content_type TEXT, encrypted_text BLOB, nonce BLOB,
            tag BLOB, content_hash TEXT, source_file TEXT, seq_index INTEGER, project TEXT DEFAULT "global",
            FOREIGN KEY (session_id) REFERENCES sessions(session_id)
        );
    ''')
    cursor.execute('CREATE VIRTUAL TABLE IF NOT EXISTS chunk_embeddings_vec USING vec0(chunk_id TEXT PRIMARY KEY, embedding float[384]);')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS semantic_links (
            source_chunk_id TEXT NOT NULL, target_chunk_id TEXT NOT NULL, similarity FLOAT NOT NULL,
            link_type TEXT DEFAULT "related", created_at TEXT,
            PRIMARY KEY (source_chunk_id, target_chunk_id),
            FOREIGN KEY (source_chunk_id) REFERENCES chunks(id),
            FOREIGN KEY (target_chunk_id) REFERENCES chunks(id)
        );
    ''')
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_links_source ON semantic_links(source_chunk_id);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_links_target ON semantic_links(target_chunk_id);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_links_similarity ON semantic_links(similarity);")
    cursor.execute('CREATE TABLE IF NOT EXISTS tags (id INTEGER PRIMARY KEY AUTOINCREMENT, name_encrypted BLOB, name_hash TEXT UNIQUE, nonce BLOB);')
    cursor.execute('CREATE TABLE IF NOT EXISTS chunk_tags (chunk_id TEXT, tag_id INTEGER, PRIMARY KEY (chunk_id, tag_id), FOREIGN KEY (chunk_id) REFERENCES chunks(id), FOREIGN KEY (tag_id) REFERENCES tags(id));')
    conn.close()

def classify_link(source_row, target_row, similarity):
    try:
        s_time = datetime.fromisoformat(source_row['timestamp'].replace('Z', '+00:00'))
        t_time = datetime.fromisoformat(target_row['timestamp'].replace('Z', '+00:00'))
        time_delta = abs((s_time - t_time).total_seconds())
    except: time_delta = float('inf')
    if similarity > 0.85 and time_delta < 86400: return 'continuation'
    if similarity > 0.80 and time_delta > 86400 * 3: return 'reference'
    return 'related'

model = None
def get_embedding_model():
    global model
    if model is None:
        old_stderr = sys.stderr
        sys.stderr = open(os.devnull, 'w')
        try: model = SentenceTransformer('all-MiniLM-L6-v2')
        finally:
            sys.stderr.close()
            sys.stderr = old_stderr
    return model

def get_or_create_tag(conn, tag_name, master_key):
    """Get tag_id for a name, creating it (encrypted) if it doesn't exist."""
    cursor = conn.cursor()
    tag_hash = hashlib.sha256((tag_name + "total-recall-salt").encode()).hexdigest()
    res = cursor.execute("SELECT id FROM tags WHERE name_hash = ?", (tag_hash,)).fetchone()
    if res: return res[0]
    
    ciphertext, nonce = encrypt_text(tag_name, master_key)
    cursor.execute('INSERT INTO tags (name_encrypted, name_hash, nonce) VALUES (?, ?, ?)', (ciphertext, tag_hash, nonce))
    return conn.last_insert_rowid()

def get_current_project_hash():
    gemini_tmp = os.path.expanduser("~/.gemini/tmp/gemini/chats")
    if not os.path.exists(gemini_tmp): return None
    projects = [os.path.join(gemini_tmp, d) for d in os.listdir(gemini_tmp) if os.path.isdir(os.path.join(gemini_tmp, d))]
    if not projects: return None
    latest_project_path = max(projects, key=os.path.getmtime)
    return os.path.basename(latest_project_path)

def where_were_we(master_key, project_tag=None, limit=10):
    conn = get_connection()
    cursor = conn.cursor()
    tags_to_try = []
    if project_tag: tags_to_try.append(project_tag)
    else:
        h = get_current_project_hash()
        if h: tags_to_try.append(h)
        tags_to_try.append(os.path.basename(os.getcwd()))
        tags_to_try.append("global")
    
    rows = []
    found_tag = "none"
    for tag in tags_to_try:
        tag_hash = hashlib.sha256((tag + "total-recall-salt").encode()).hexdigest()
        rows = cursor.execute('''
            SELECT c.id, c.role, c.timestamp, c.encrypted_text, c.nonce
            FROM chunks c JOIN chunk_tags ct ON c.id = ct.chunk_id JOIN tags t ON ct.tag_id = t.id
            WHERE t.name_hash = ? ORDER BY c.timestamp DESC LIMIT ?
        ''', (tag_hash, limit)).fetchall()
        if rows:
            found_tag = tag
            break
            
    print(f"\n--- WHERE WERE WE: '{found_tag}' ---")
    if not rows:
        print("No recent messages found.")
        return
        
    for row in reversed(rows):
        try:
            text = decrypt_text(row[3], row[4], master_key)
            snippet = (text[:120] + '...') if len(text) > 120 else text
            print(f"[{row[2]}] {row[1].upper()}: {snippet}")
        except: print(f"[{row[2]}] {row[1].upper()}: [Decryption Error]")
    conn.close()

def get_last_ingest_time(conn):
    cursor = conn.cursor()
    cursor.execute('CREATE TABLE IF NOT EXISTS kv_store (key TEXT PRIMARY KEY, value TEXT);')
    res = cursor.execute("SELECT value FROM kv_store WHERE key = 'last_ingest_time'").fetchone()
    return float(res[0]) if res else 0

def set_last_ingest_time(conn, timestamp):
    cursor = conn.cursor()
    cursor.execute("INSERT OR REPLACE INTO kv_store (key, value) VALUES ('last_ingest_time', ?)", (str(timestamp),))

def ingest_history(master_key, target_path=None):
    init_db()
    conn = get_connection()
    cursor = conn.cursor()
    gemini_tmp = os.path.expanduser("~/.gemini/tmp")
    
    start_time = datetime.now().timestamp()

    if target_path:
        chat_files = [target_path]
    else:
        # Get the last time we successfully ran a scan
        last_run = get_last_ingest_time(conn)
        
        all_files = glob.glob(f"{gemini_tmp}/*/chats/**/*.jsonl", recursive=True)
        # Look for files modified since our last scan (with a 5-min safety overlap)
        chat_files = [f for f in all_files if os.path.getmtime(f) > (last_run - 300)]
        
        # Always include the absolute latest file just in case
        if all_files and not chat_files:
            chat_files = [max(all_files, key=os.path.getmtime)]

    new_chunk_ids = []

    for file_path in chat_files:
        if not os.path.exists(file_path): continue
        with open(file_path, 'r') as f:
            session_metadata = None
            session_messages = []
            for line in f:
                try: data = json.loads(line)
                except: continue
                if "sessionId" in data and session_metadata is None:
                    session_metadata = data
                    cursor.execute('INSERT OR IGNORE INTO sessions (session_id, source_file, ingested_at, message_count, project) VALUES (?, ?, datetime("now"), ?, ?)', (data['sessionId'], file_path, 0, "global"))
                    continue
                if "id" in data and "type" in data and data['type'] in ['user', 'gemini']:
                    session_messages.append(data)

            for idx, data in enumerate(session_messages):
                msg_id = data['id']
                if cursor.execute("SELECT 1 FROM chunks WHERE id = ?", (msg_id,)).fetchone(): continue
                text = ""
                if data['type'] == 'user':
                    text = " ".join([p.get('text', '') for p in data.get('content', []) if isinstance(p, dict)])
                else: text = data.get('content', '')
                if not text.strip(): continue
                
                ciphertext, nonce = encrypt_text(text, master_key)
                content_hash = hashlib.sha256(text.encode()).hexdigest()
                
                # Lazy-load model only if we actually have new chunks to process
                embed_model = get_embedding_model()
                embedding = embed_model.encode(text, show_progress_bar=False)
                
                path_parts = file_path.split(os.sep)
                try:
                    chats_idx = path_parts.index('chats')
                    project_hash = path_parts[chats_idx + 1]
                    if ".jsonl" in project_hash: project_hash = "global"
                except: project_hash = "global"
                
                project_dir = "global"
                try:
                    pdir = path_parts[chats_idx - 2]
                    if pdir not in ['gemini', 'tmp', 'chats', '.gemini']: project_dir = pdir
                except: pass
                
                cursor.execute('INSERT INTO chunks (id, session_id, timestamp, role, encrypted_text, nonce, content_hash, source_file, seq_index) VALUES (?,?,?,?,?,?,?,?,?)',
                               (msg_id, session_metadata['sessionId'] if session_metadata else "unknown", data.get('timestamp',''), data['type'], ciphertext, nonce, content_hash, file_path, idx))
                cursor.execute('INSERT INTO chunk_embeddings_vec (chunk_id, embedding) VALUES (?,?)', (msg_id, embedding))
                
                for tname in ["global", project_hash, project_dir]:
                    tid = get_or_create_tag(conn, tname, master_key)
                    cursor.execute("INSERT OR IGNORE INTO chunk_tags (chunk_id, tag_id) VALUES (?, ?)", (msg_id, tid))
                new_chunk_ids.append(msg_id)
    
    if new_chunk_ids: 
        link_new_chunks(conn, new_chunk_ids)
    
    # Update the last ingest time if we just did a full-ish scan
    if not target_path:
        set_last_ingest_time(conn, start_time)
        
    conn.close()

def link_new_chunks(conn, new_ids, threshold=0.75):
    cursor = conn.cursor()
    all_em = {r[0]: np.frombuffer(r[1], dtype=np.float32) for r in cursor.execute("SELECT chunk_id, embedding FROM chunk_embeddings_vec").fetchall()}
    all_meta = {r[0]: {"session_id": r[1], "timestamp": r[2]} for r in cursor.execute("SELECT id, session_id, timestamp FROM chunks").fetchall()}
    for sid in new_ids:
        if sid not in all_em: continue
        sv = all_em[sid]
        for tid, tv in all_em.items():
            if sid == tid or all_meta[sid]['session_id'] == all_meta[tid]['session_id']: continue
            sim = np.dot(sv, tv) / (np.linalg.norm(sv) * np.linalg.norm(tv))
            if sim >= threshold:
                lt = classify_link(all_meta[sid], all_meta[tid], sim)
                cursor.execute('INSERT OR IGNORE INTO semantic_links (source_chunk_id, target_chunk_id, similarity, link_type, created_at) VALUES (?, ?, ?, ?, ?)',
                               (sid, tid, float(sim), lt, datetime.now(timezone.utc).isoformat()))

def search_history(query, master_key, top_n=5):
    conn = get_connection()
    cursor = conn.cursor()
    embed_model = get_embedding_model()
    qe = embed_model.encode(query, show_progress_bar=False)
    sys.stdout.write("\r" + " " * 100 + "\r")
    
    # Fast KNN search using sqlite-vec MATCH
    scored = cursor.execute('''
        SELECT chunk_id, distance
        FROM chunk_embeddings_vec
        WHERE embedding MATCH ? AND k = ?
        ORDER BY distance
    ''', (qe.tobytes(), top_n * 2)).fetchall()
    
    if not scored: return
    print(f"\n--- RECALL RESULTS FOR: '{query}' ---")
    seen = set()
    for cid, dist in scored:
        if cid in seen: continue
        # Distance to similarity (approx)
        sim = 1.0 - (dist / 2.0)
        if sim < 0.3: continue
        
        m = cursor.execute("SELECT session_id, seq_index FROM chunks WHERE id = ?", (cid,)).fetchone()
        if not m: continue
        win = cursor.execute('SELECT id, role, timestamp, encrypted_text, nonce FROM chunks WHERE session_id = ? AND seq_index BETWEEN ? AND ? ORDER BY seq_index ASC', (m[0], m[1]-3, m[1]+3)).fetchall()
        print(f"\n[Match Similarity: {sim:.2f}]")
        print("-" * 60)
        for r in win:
            seen.add(r[0])
            try:
                t = decrypt_text(r[3], r[4], master_key)
                p = ">> " if r[0] == cid else "   "
                print(f"{p}[{r[2]}] {r[1].upper()}: {t}")
            except: print(f"   [{r[2]}] {r[1].upper()}: [Decryption Error]")
        print("-" * 60)
        if len(seen) >= top_n: break
    conn.close()

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "ingest":
        mk = get_master_key()
        ingest_history(mk, sys.argv[2] if len(sys.argv) > 2 else None)
    elif len(sys.argv) > 1 and sys.argv[1] == "www":
        mk = get_master_key()
        where_were_we(mk, sys.argv[2] if len(sys.argv) > 2 else None)
    elif len(sys.argv) > 1 and sys.argv[1] == "search":
        mk = get_master_key()
        search_history(sys.argv[2] if len(sys.argv) > 2 else "", mk)
    else: init_db()
