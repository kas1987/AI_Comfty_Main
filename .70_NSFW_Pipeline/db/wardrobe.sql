-- Wardrobe inventory. Atomic garments stay separate from outfits.
-- Visual tags (color, material, fit) are not LoRA trigger tokens.
-- SQLite stores the array and JSON columns as JSON text.
-- character_id points at the Atlas character id. That table lives in another database.

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS wardrobe_items (
    item_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    category TEXT NOT NULL CHECK (category IN (
        'top', 'bottom', 'outerwear', 'footwear', 'accessory', 'undergarment', 'one_piece'
    )),
    sub_category TEXT,
    layer_order INTEGER NOT NULL DEFAULT 1 CHECK (layer_order BETWEEN 0 AND 4),
    color_palette TEXT NOT NULL,
    materials TEXT,
    fit_silhouette TEXT,
    condition_wear TEXT,
    formality_tier TEXT,
    prompt_tokens TEXT NOT NULL,
    negative_tokens TEXT,
    recommended_lora_trigger TEXT,
    metadata TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS outfits (
    outfit_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    aesthetic_theme TEXT,
    context_season TEXT,
    default_vibe TEXT,
    compiled_prompt_override TEXT,
    metadata TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS outfit_components (
    outfit_id TEXT NOT NULL REFERENCES outfits(outfit_id) ON DELETE CASCADE,
    item_id TEXT NOT NULL REFERENCES wardrobe_items(item_id) ON DELETE RESTRICT,
    is_optional INTEGER NOT NULL DEFAULT 0,
    layer_override INTEGER CHECK (layer_override IS NULL OR layer_override BETWEEN 0 AND 4),
    sort_index INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (outfit_id, item_id)
);

CREATE TABLE IF NOT EXISTS character_wardrobes (
    character_id TEXT NOT NULL,
    outfit_id TEXT NOT NULL REFERENCES outfits(outfit_id) ON DELETE CASCADE,
    is_signature_look INTEGER NOT NULL DEFAULT 0,
    fit_adjustments TEXT,
    PRIMARY KEY (character_id, outfit_id)
);

CREATE INDEX IF NOT EXISTS idx_wardrobe_items_category ON wardrobe_items(category, layer_order);
CREATE INDEX IF NOT EXISTS idx_outfit_components_item ON outfit_components(item_id);
CREATE INDEX IF NOT EXISTS idx_character_wardrobes_outfit ON character_wardrobes(outfit_id);
