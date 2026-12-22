use serde::Serialize;
use serde_json::Value;
use std::fs;
use std::path::{Path, PathBuf};

#[derive(Clone, Debug, Serialize)]
pub struct AuthorPhoto {
    pub name: String,
    pub url: String,
    pub kind: String,
}

#[derive(Clone, Debug, Serialize)]
pub struct PhotoSet {
    pub thumbnail: Option<String>,
    pub author: Vec<AuthorPhoto>,
}

pub fn shelf_dir(hub_root: &Path) -> PathBuf {
    hub_root
        .join("Models")
        .join("loras")
        .join("Krea2")
        .join("characters")
        .join("RLY_Thot")
}

pub fn valid_slug(slug: &str) -> bool {
    !slug.is_empty()
        && slug
            .chars()
            .all(|ch| ch.is_ascii_lowercase() || ch.is_ascii_digit())
}

pub fn valid_author_name(name: &str) -> bool {
    let path = Path::new(name);
    path.file_name().and_then(|value| value.to_str()) == Some(name)
        && name.to_ascii_lowercase().ends_with(".jpg")
        && !name.contains("..")
}

pub fn sniff_media(path: &Path) -> Option<(&'static str, &'static str)> {
    let mut file = fs::File::open(path).ok()?;
    let mut bytes = [0u8; 16];
    let read = std::io::Read::read(&mut file, &mut bytes).ok()?;
    let bytes = &bytes[..read];
    if bytes.starts_with(&[0xFF, 0xD8, 0xFF]) {
        return Some(("image/jpeg", "image"));
    }
    if bytes.starts_with(&[0x89, b'P', b'N', b'G']) {
        return Some(("image/png", "image"));
    }
    if bytes.len() >= 12 && &bytes[8..12] == b"WEBP" {
        return Some(("image/webp", "image"));
    }
    if bytes.len() >= 8 && &bytes[4..8] == b"ftyp" {
        return Some(("video/mp4", "video"));
    }
    None
}

pub fn folder_for_slug(hub_root: &Path, slug: &str, profile: Option<&Value>) -> Option<PathBuf> {
    if !valid_slug(slug) {
        return None;
    }
    let shelf = shelf_dir(hub_root);
    if let Some(name) = profile.and_then(|value| value.get("name")).and_then(Value::as_str) {
        let candidate = shelf.join(name);
        if candidate.is_dir() {
            return Some(candidate);
        }
    }
    let entries = fs::read_dir(&shelf).ok()?;
    for entry in entries.flatten() {
        let folder = entry.path();
        if !folder.is_dir() {
            continue;
        }
        let card_path = folder.join("character.json");
        let Ok(text) = fs::read_to_string(card_path) else {
            continue;
        };
        let Ok(card) = serde_json::from_str::<Value>(&text) else {
            continue;
        };
        if card.get("slug").and_then(Value::as_str) == Some(slug) {
            return Some(folder);
        }
    }
    None
}

pub fn author_frames(folder: &Path) -> Vec<String> {
    let author = folder.join("author");
    let Ok(entries) = fs::read_dir(author) else {
        return Vec::new();
    };
    let mut names: Vec<String> = entries
        .flatten()
        .filter_map(|entry| {
            let name = entry.file_name().to_string_lossy().to_string();
            if entry.path().is_file() && valid_author_name(&name) {
                Some(name)
            } else {
                None
            }
        })
        .collect();
    names.sort();
    names
}

pub fn photo_set(hub_root: &Path, slug: &str, profile: Option<&Value>) -> PhotoSet {
    let folder = folder_for_slug(hub_root, slug, profile);
    let frames = folder
        .as_ref()
        .map(|path| author_frames(path))
        .unwrap_or_default();
    let mut author = Vec::new();
    let mut thumbnail = None;
    for name in frames {
        let kind = folder
            .as_ref()
            .and_then(|path| sniff_media(&path.join("author").join(&name)))
            .map(|(_, kind)| kind.to_string())
            .unwrap_or_else(|| "unknown".to_string());
        if thumbnail.is_none() && kind == "image" {
            thumbnail = Some(format!("/api/media/{slug}/thumb"));
        }
        author.push(AuthorPhoto {
            url: format!("/api/media/{slug}/author/{name}"),
            name,
            kind,
        });
    }
    PhotoSet { thumbnail, author }
}

pub fn author_path(hub_root: &Path, slug: &str, name: &str, profile: Option<&Value>) -> Option<PathBuf> {
    if !valid_author_name(name) {
        return None;
    }
    let folder = folder_for_slug(hub_root, slug, profile)?;
    let path = folder.join("author").join(name);
    if path.is_file() {
        Some(path)
    } else {
        None
    }
}

pub fn thumb_path(hub_root: &Path, slug: &str, profile: Option<&Value>) -> Option<PathBuf> {
    let folder = folder_for_slug(hub_root, slug, profile)?;
    for name in author_frames(&folder) {
        let path = folder.join("author").join(name);
        if sniff_media(&path).is_some_and(|(_, kind)| kind == "image") {
            return Some(path);
        }
    }
    None
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn rejects_path_escape_and_non_author_names() {
        assert!(valid_slug("aspen"));
        assert!(!valid_slug("../aspen"));
        assert!(valid_author_name("01.jpg"));
        assert!(!valid_author_name("../01.jpg"));
        assert!(!valid_author_name("preview.jpg.exe"));
        assert!(!valid_author_name("note.png"));
    }
}
