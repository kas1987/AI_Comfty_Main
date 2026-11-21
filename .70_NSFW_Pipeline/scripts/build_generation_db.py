import os
import sqlite3
import json
import hashlib
from PIL import Image
import datetime

from db_paths import GENERATIONS_TRACKER_DB, PIPELINE_ROOT

DB_PATH = str(GENERATIONS_TRACKER_DB)
IMAGE_DIR = str(PIPELINE_ROOT / "archive" / ".01_OUT")

def setup_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Create the main table for generations
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS generations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        file_hash TEXT UNIQUE,
        file_path TEXT,
        folder_name TEXT,
        creation_date TIMESTAMP,
        checkpoint TEXT,
        positive_prompt TEXT,
        negative_prompt TEXT,
        dimensions TEXT,
        score_tags TEXT,
        user_rating INTEGER,
        user_notes TEXT
    )
    ''')
    
    # Create an index for faster querying
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_checkpoint ON generations(checkpoint)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_folder ON generations(folder_name)')
    
    conn.commit()
    return conn

def get_file_hash(filepath):
    hasher = hashlib.md5()
    with open(filepath, 'rb') as f:
        buf = f.read(65536)
        while len(buf) > 0:
            hasher.update(buf)
            buf = f.read(65536)
    return hasher.hexdigest()

def extract_metadata(img_path):
    metadata = {
        "checkpoint": "Unknown",
        "positive_prompt": "",
        "negative_prompt": "",
        "dimensions": ""
    }
    try:
        with Image.open(img_path) as img:
            metadata["dimensions"] = f"{img.width}x{img.height}"
            info = img.info
            if 'prompt' in info:
                prompt_json = json.loads(info['prompt'])
                pos_prompt = ""
                neg_prompt = ""
                
                # Simple heuristic to find positive vs negative text
                texts = []
                for node_id, node in prompt_json.items():
                    class_type = node.get("class_type", "")
                    
                    if "CheckpointLoader" in class_type:
                        ckpt = node.get("inputs", {}).get("ckpt_name", "")
                        if ckpt:
                            metadata["checkpoint"] = ckpt
                            
                    if "CLIPTextEncode" in class_type or "Text" in class_type:
                        t = node.get("inputs", {}).get("text", "")
                        if isinstance(t, str) and t.strip():
                            texts.append(t.strip())
                
                if len(texts) == 1:
                    metadata["positive_prompt"] = texts[0]
                elif len(texts) >= 2:
                    # Usually positive is the longer one or first one depending on workflow. 
                    # Assuming positive is the one with 'score_9' or longer
                    texts.sort(key=len, reverse=True)
                    if "score_" in texts[0] and "score_4" not in texts[0]:
                        metadata["positive_prompt"] = texts[0]
                        metadata["negative_prompt"] = texts[1]
                    else:
                        metadata["positive_prompt"] = texts[0]
                        metadata["negative_prompt"] = texts[1]

    except Exception as e:
        pass
        
    return metadata

def populate_db(conn):
    cursor = conn.cursor()
    count = 0
    
    print(f"Scanning directory: {IMAGE_DIR}...")
    
    for root, dirs, files in os.walk(IMAGE_DIR):
        png_files = [f for f in files if f.lower().endswith('.png')]
        folder_name = os.path.basename(root)
        
        for f in png_files:
            file_path = os.path.join(root, f)
            file_hash = get_file_hash(file_path)
            
            # Check if exists
            cursor.execute("SELECT id FROM generations WHERE file_hash=?", (file_hash,))
            if cursor.fetchone():
                continue # Skip existing
                
            # Extract
            meta = extract_metadata(file_path)
            
            # Extract score tags from positive prompt for easy filtering
            score_tags = ",".join([word.strip() for word in meta["positive_prompt"].split(',') if "score_" in word.strip()])
            
            # Insert
            cursor.execute('''
            INSERT INTO generations 
            (file_hash, file_path, folder_name, creation_date, checkpoint, positive_prompt, negative_prompt, dimensions, score_tags)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                file_hash, 
                file_path, 
                folder_name, 
                datetime.datetime.now(), 
                meta["checkpoint"], 
                meta["positive_prompt"], 
                meta["negative_prompt"], 
                meta["dimensions"],
                score_tags
            ))
            
            count += 1
            if count % 100 == 0:
                print(f"Processed {count} images...")
                conn.commit()
                
    conn.commit()
    print(f"Database update complete! Added {count} new images.")

if __name__ == "__main__":
    conn = setup_db()
    populate_db(conn)
    conn.close()
    print(f"Database is ready at {DB_PATH}")
