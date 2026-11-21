import urllib.request
import urllib.parse
import json
import copy

# ComfyUI server address
SERVER_ADDRESS = "127.0.0.1:8188"
CLIENT_ID = "batch_runner_123"

# Path to the workflow JSON (saved in API format)
# You must save your workflow in ComfyUI (Settings -> Enable Dev Mode -> Save (API))
# and point this path to it.
WORKFLOW_API_JSON_PATH = r"D:\.000_AI\workflows\batch_api.json"

# The 8 hedged Polish variations we created
PROMPTS = [
    # 1. Casual Window Light
    {
        "positive": "score_9, score_8_up, score_7_up, score_6_up, 1girl, 25 year old woman, (polish ethnicity, slavic facial features:1.2), (heavy glamorous makeup:0.8), (natural skin texture:1.1), casual clothes, sitting by a window, (soft overcast natural light:1.2), (direct harsh sunlight:0.8)",
        "negative": "score_4, score_3, score_2, score_1, (3d, cartoon, anime:0.9), (plastic skin, flawless retouching:0.9), (instagram filter:1.1), bad anatomy",
        "ckpt": "ponyRealism_V23.safetensors"
    },
    # 2. High-End Cinematic Portrait (SDXL)
    {
        "positive": "photorealistic portrait of a 24 year old polish woman, (distinctive eastern european bone structure, pale skin:1.2), (generic instagram face:0.8), (dramatic soft side lighting:1.2), (flat studio flash:0.8), heavy-lidded eyes, natural skin texture, visible pores, 85mm lens, raw photography",
        "negative": "(illustration, 3d render, cgi:0.9), (perfect symmetry:0.9), (airbrushed skin:1.2), deformed, bad anatomy, blur",
        "ckpt": "cyberrealisticXL_v90.safetensors"
    },
    # 3. Intimate Bedroom / Boudoir
    {
        "positive": "score_9, score_8_up, score_7_up, score_6_up, 1girl, polish woman, adult, (natural teardrop saggy breasts:1.2), (silicone implants, perky:0.8), (warm golden hour rays:1.2), (bright overhead room light:0.8), messy bed sheets, sultry expression, body tattoos, creamy warm skin highlight",
        "negative": "score_4, score_3, score_2, score_1, (drawing, painting, anime:0.9), (flat lighting:0.9), (professional studio setup:1.1), distorted proportions",
        "ckpt": "uberRealisticPornMergePonyxl_xlV6Final.safetensors"
    },
    # 4. Candid Street Photography
    {
        "positive": "score_9, score_8_up, score_7_up, score_6_up, 1girl, polish woman, (candid smartphone photo on the streets of warsaw:1.2), (perfectly posed eye contact:0.8), winter coat, walking, (shallow depth of field:1.1), natural city lighting, unedited, raw photo",
        "negative": "score_4, score_3, score_2, score_1, (render, cartoon:0.9), (professional photoshoot:1.2), (studio backdrop:1.1), looking at viewer",
        "ckpt": "pornmasterProPony_realismV1.safetensors"
    },
    # 5. Athletic / Fitness
    {
        "positive": "score_9, score_8_up, score_7_up, score_6_up, 1girl, 24 year old polish woman, (slim athletic physique, toned stomach:1.2), (extreme bodybuilder muscles:0.8), yoga pants, sports bra, gym mirror selfie, (harsh gym lighting:1.2), (soft flattering light:0.8), sweaty skin",
        "negative": "score_4, score_3, score_2, score_1, (3d, anime, illustration:0.9), (obesity, excess weight:0.9), (unrealistic proportions:1.1), bad anatomy",
        "ckpt": "babesByStableYogiPony_ponyV3.safetensors"
    },
    # 6. Dramatic Noir / Low Key
    {
        "positive": "score_9, score_8_up, score_7_up, score_6_up, 1girl, polish woman, (intense sultry expression:1.2), (smiling, happy:0.8), (navel piercing, dark eye makeup:1.1), (deep low key shadows, rim light:1.2), (bright ambient light:0.8), black lingerie, dark moody room",
        "negative": "score_4, score_3, score_2, score_1, (cartoon, cgi:0.9), (overexposed, washed out:1.1), (daylight:1.1), bad anatomy",
        "ckpt": "Pony\\CyberRealisticPony_V16.0_FP16.safetensors"
    },
    # 7. Natural Morning Routine
    {
        "positive": "score_9, score_8_up, score_7_up, score_6_up, 1girl, polish woman, (messy bedhead hair, no makeup:1.2), (perfectly styled hair, lipstick:0.8), oversized t-shirt, drinking coffee, (morning window light:1.2), (warm shadows:1.1), natural skin texture",
        "negative": "score_4, score_3, score_2, score_1, (3d, illustration:0.9), (glamour shot:1.2), (studio lighting:1.1), deformed",
        "ckpt": "Pony\\ponyRealism_V23ULTRA.safetensors"
    },
    # 8. Retro / Flash Snapshot
    {
        "positive": "amateur polaroid snapshot, 24 year old polish woman, (direct on-camera flash, red eye effect:1.2), (professional three-point lighting:0.8), (gritty film grain, slight motion blur:1.2), (perfect sharpness:0.8), party dress, dark background, natural skin texture, unedited",
        "negative": "(3d, render, illustration:0.9), (professional retouching:1.2), (soft box lighting:1.1), clean digital look, bad anatomy",
        "ckpt": "Pony\\cyberrealisticXL_v90.safetensors"
    }
]

def queue_prompt(prompt_workflow):
    p = {"prompt": prompt_workflow, "client_id": CLIENT_ID}
    data = json.dumps(p).encode('utf-8')
    req = urllib.request.Request(f"http://{SERVER_ADDRESS}/prompt", data=data)
    try:
        response = urllib.request.urlopen(req)
        return json.loads(response.read())
    except Exception as e:
        print(f"Error queueing prompt: {e}")
        return None

def main():
    try:
        with open(WORKFLOW_API_JSON_PATH, 'r', encoding='utf-8') as f:
            base_workflow = json.load(f)
    except FileNotFoundError:
        print(f"ERROR: Could not find the workflow file at {WORKFLOW_API_JSON_PATH}")
        print("Please save your ComfyUI workflow in API format to this location.")
        return

    # Find the node IDs for Checkpoint Loader, Positive Text, and Negative Text
    # (These IDs change depending on the user's workflow, so we have to dynamically find them)
    ckpt_id, pos_id, neg_id = None, None, None
    
    for node_id, node in base_workflow.items():
        class_type = node.get("class_type")
        if class_type == "CheckpointLoaderSimple" or class_type == "CheckpointLoader":
            ckpt_id = node_id
        # We assume the largest text block is positive, or rely on typical default IDs if complex.
        # For simplicity, we'll look for CLIPTextEncode nodes.
    
    # Very basic heuristic for finding pos/neg in a standard workflow:
    text_nodes = []
    for node_id, node in base_workflow.items():
        if "CLIPTextEncode" in node.get("class_type", "") or "Text" in node.get("class_type", ""):
            if "text" in node.get("inputs", {}):
                text_nodes.append(node_id)
                
    if len(text_nodes) >= 2:
        # Assuming lower ID is positive, or based on inputs.
        # This is highly dependent on workflow. You may need to hardcode the IDs below if it fails:
        pos_id = text_nodes[0]
        neg_id = text_nodes[1]
    
    print(f"Detected Checkpoint Node: {ckpt_id}")
    print(f"Detected Text Nodes: {pos_id} and {neg_id}")
    print("If this is incorrect, open this script and hardcode the IDs based on your JSON.")

    print("\nStarting Batch Queue...")
    for i, variation in enumerate(PROMPTS):
        workflow_copy = copy.deepcopy(base_workflow)
        
        # Inject the checkpoint
        if ckpt_id and ckpt_id in workflow_copy:
            # You might need path mapping here depending on how models are structured in your DB
            workflow_copy[ckpt_id]["inputs"]["ckpt_name"] = variation["ckpt"]
            
        # Inject the prompts
        if pos_id and pos_id in workflow_copy:
            workflow_copy[pos_id]["inputs"]["text"] = variation["positive"]
        if neg_id and neg_id in workflow_copy:
            workflow_copy[neg_id]["inputs"]["text"] = variation["negative"]
            
        # Queue the job
        res = queue_prompt(workflow_copy)
        if res:
            print(f"[{i+1}/8] Successfully queued prompt variation. Prompt ID: {res.get('prompt_id')}")
        else:
            print(f"[{i+1}/8] Failed to queue prompt variation.")

if __name__ == "__main__":
    main()
