# WhatsApp Chat Decrypter & Key Extractor CLI Tool

An interactive command-line interface (CLI) tool to extract the encryption key from an Android phone and decrypt encrypted WhatsApp backups (`msgstore.db.crypt14`/`crypt15`) into a standard SQLite database (`msgstore.db`).

---

## 📂 Working Structure

```text
Command line tool/
├── main.py                # Interactive CLI entry point script
├── requirements.txt       # CLI tool Python dependencies
├── encrypted_backup.key   # [Generated] Encryption key file (64-byte hex representation)
└── msgstore.db            # [Generated] Decrypted SQLite database containing WhatsApp chats
```

### File Details
* **`main.py`**: The driver script containing logic for options selection, key validation, and launching sub-processes.
* **`requirements.txt`**: List of dependencies required to run the CLI tools and key extraction logic.
* **`encrypted_backup.key`**: Created when you provide a hex key or extract it from a phone. It is used by decryption tools.
* **`msgstore.db`**: The final output database file. Once created, this file can be moved into the **WhatsApp Viewer** application folder for visualization and analysis.

---

## 🛠️ Requirements & Installation

1. **Python**: Python 3.7+ is recommended.
2. **Install CLI utilities**:
   You can install the dependencies listed in `requirements.txt` via pip:
   ```bash
   pip install -r requirements.txt
   ```
   *Note: `main.py` will also attempt to dynamically check and install/update `wakdbe` when you select the extraction option.*

---

## 🚀 How to Use

Run the CLI tool from your terminal:
```bash
python main.py
```

You will see the main menu options:
```text
  1. Decrypted Chat with key
  2. Extract key from phone
  3. Exit
```

### Option 1: Decrypt Chat with key
If you already have your WhatsApp encryption key and the encrypted database file:
1. Select Option **1**.
2. Enter the path to your encrypted file (e.g. `msgstore.db.crypt14` or `msgstore.db.crypt15`).
3. Enter the 64-character hex encryption key.
4. The script will write the `encrypted_backup.key` file, decrypt the database, and verify the resulting SQLite structure.
5. The output database will be saved as **`msgstore.db`** in the same folder.

### Option 2: Extract key from phone
If you need to extract the encryption key from your physical Android device:
1. Select Option **2**.
2. **Enable USB Debugging on your phone**:
   * Go to **Settings** -> **About Phone**.
   * Tap **Build Number** 7 times to enable Developer Options.
   * Go to **Settings** -> **Developer Options** -> Enable **USB Debugging**.
3. Connect your Android device to your computer via USB.
4. Unlock the phone screen and allow USB authorization if prompted.
5. Press **Enter** in the console.
6. The script will install/update the `wakdbe` tool and orchestrate the key extraction process.
7. Once finished, copy the extracted key or database file for decryption.
