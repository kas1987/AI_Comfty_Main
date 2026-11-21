import sqlite3
import sys

DB_PATH = r"D:\.000_AI\generations_tracker.db"

def search_prompts(keyword):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        SELECT id, folder_name, checkpoint, positive_prompt, dimensions 
        FROM generations 
        WHERE positive_prompt LIKE ? OR folder_name LIKE ?
        LIMIT 5
    ''', (f'%{keyword}%', f'%{keyword}%'))
    
    results = cursor.fetchall()
    conn.close()
    
    if not results:
        print(f"No results found for '{keyword}'.")
        return
        
    print(f"\n--- Top 5 Results for '{keyword}' ---")
    for row in results:
        print(f"\n[ID: {row[0]}] Folder: {row[1]} | Size: {row[4]}")
        print(f"Model: {row[2]}")
        prompt = row[3][:150] + "..." if len(row[3]) > 150 else row[3]
        print(f"Prompt: {prompt}")

def rate_image(img_id, rating, notes):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        UPDATE generations 
        SET user_rating = ?, user_notes = ? 
        WHERE id = ?
    ''', (rating, notes, img_id))
    conn.commit()
    conn.close()
    print(f"Updated Image ID {img_id} with Rating: {rating}/10 and Notes: '{notes}'")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage:")
        print("  python db_helper.py search <keyword>")
        print("  python db_helper.py rate <id> <rating_1_to_10> \"<notes>\"")
        sys.exit(1)
        
    command = sys.argv[1].lower()
    
    if command == "search" and len(sys.argv) >= 3:
        search_prompts(sys.argv[2])
    elif command == "rate" and len(sys.argv) >= 5:
        rate_image(sys.argv[2], sys.argv[3], sys.argv[4])
    else:
        print("Invalid arguments.")
