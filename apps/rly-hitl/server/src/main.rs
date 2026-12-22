mod flags;
mod photos;

use axum::body::Body;
use axum::extract::{Path, Query, State};
use axum::http::{header, HeaderMap, StatusCode};
use axum::response::Response;
use axum::routing::get;
use axum::{Json, Router};
use flags::{flags_for, priority_for, Flag};
use photos::{author_path, photo_set, sniff_media, thumb_path, PhotoSet};
use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::env;
use std::fs;
use std::net::SocketAddr;
use std::path::{Path as FsPath, PathBuf};
use std::sync::Arc;
use std::time::UNIX_EPOCH;
use tower_http::cors::CorsLayer;
use tower_http::services::{ServeDir, ServeFile};

#[derive(Clone)]
struct AppState {
    hub_root: PathBuf,
}

#[derive(Deserialize, Default)]
struct MediaQuery {
    thumb: Option<String>,
}

#[derive(Serialize)]
struct RosterItem {
    slug: String,
    name: String,
    age_years: Option<i64>,
    residence: String,
    review_status: String,
    priority: String,
    flag_count: usize,
    flags: Vec<Flag>,
    thumbnail: Option<String>,
    author_count: usize,
    personality: String,
}

#[derive(Serialize)]
struct ProfilePayload {
    profile: Value,
    flags: Vec<Flag>,
    priority: String,
    photos: PhotoSet,
    analysis: Option<Value>,
}

fn hub_root() -> PathBuf {
    if let Ok(explicit) = env::var("RLY_HUB_ROOT") {
        return PathBuf::from(explicit);
    }
    let manifest = PathBuf::from(env!("CARGO_MANIFEST_DIR"));
    manifest
        .join("../../..")
        .canonicalize()
        .unwrap_or_else(|_| manifest.join("../../.."))
}

fn profiles_dir(root: &FsPath) -> PathBuf {
    root.join("docs").join("rly").join("profiles")
}

fn analysis_dir(root: &FsPath) -> PathBuf {
    root.join("docs")
        .join("rly")
        .join("analysis")
        .join("characters")
}

fn analysis_path(root: &FsPath, slug: &str) -> Option<PathBuf> {
    if !photos::valid_slug(slug) {
        return None;
    }
    let dir = analysis_dir(root);
    let file_name = format!("{slug}.json");
    let path = dir.join(&file_name);
    if path.file_name().and_then(|name| name.to_str()) != Some(file_name.as_str()) {
        return None;
    }
    let canon_dir = std::fs::canonicalize(&dir).ok()?;
    let canon_path = std::fs::canonicalize(&path).ok()?;
    if !canon_path.starts_with(&canon_dir) || !canon_path.is_file() {
        return None;
    }
    Some(canon_path)
}

fn nonempty_str(value: &Value, key: &str) -> bool {
    value
        .get(key)
        .and_then(Value::as_str)
        .is_some_and(|text| !text.trim().is_empty())
}

fn history_pass_ok(value: &Value) -> bool {
    value.is_object()
        && nonempty_str(value, "pass_id")
        && nonempty_str(value, "kind")
        && nonempty_str(value, "source")
        && nonempty_str(value, "status")
        && value.get("finding").is_some_and(Value::is_object)
}

fn analysis_history_ok(value: &Value, slug: &str) -> bool {
    value.get("schema").and_then(Value::as_str) == Some("rly.character_analysis_history.v1")
        && value.get("slug").and_then(Value::as_str) == Some(slug)
        && value.get("canon_overwrite").and_then(Value::as_bool) == Some(false)
        && value.get("review_status_unchanged").and_then(Value::as_bool) == Some(true)
        && value.get("passes").and_then(Value::as_array).is_some_and(|rows| {
            !rows.is_empty() && rows.iter().all(history_pass_ok)
        })
}

fn load_analysis(root: &FsPath, slug: &str) -> Option<Value> {
    let path = analysis_path(root, slug)?;
    let text = fs::read_to_string(path).ok()?;
    let value: Value = serde_json::from_str(&text).ok()?;
    if analysis_history_ok(&value, slug) {
        Some(value)
    } else {
        eprintln!("warning: omitting malformed analysis history for {slug}");
        None
    }
}

fn thumb_cache_path(root: &FsPath, slug: &str, src_path: &FsPath) -> Option<PathBuf> {
    if !photos::valid_slug(slug) {
        return None;
    }
    let file_name = src_path.file_name()?.to_str()?;
    let cached = root
        .join("apps")
        .join("rly-hitl")
        .join(".cache")
        .join("thumbs")
        .join(slug)
        .join(format!("{file_name}.webp"));
    if cached.is_file() {
        let src_mtime = fs::metadata(src_path).ok()?.modified().ok()?;
        let cache_mtime = fs::metadata(&cached).ok()?.modified().ok()?;
        if cache_mtime >= src_mtime {
            return Some(cached);
        }
    }
    None
}

fn load_profile(root: &FsPath, slug: &str) -> Result<Value, StatusCode> {
    let path = profiles_dir(root).join(format!("{slug}_profile.json"));
    let text = fs::read_to_string(path).map_err(|_| StatusCode::NOT_FOUND)?;
    serde_json::from_str(&text).map_err(|_| StatusCode::INTERNAL_SERVER_ERROR)
}

fn load_roster(root: &FsPath) -> Result<Vec<RosterItem>, StatusCode> {
    let dir = profiles_dir(root);
    let mut items = Vec::new();
    let entries = fs::read_dir(&dir).map_err(|_| StatusCode::INTERNAL_SERVER_ERROR)?;
    for entry in entries.flatten() {
        let path = entry.path();
        if path.extension().and_then(|ext| ext.to_str()) != Some("json") {
            continue;
        }
        let text = fs::read_to_string(&path).map_err(|_| StatusCode::INTERNAL_SERVER_ERROR)?;
        let profile: Value =
            serde_json::from_str(&text).map_err(|_| StatusCode::INTERNAL_SERVER_ERROR)?;
        let flags = flags_for(&profile);
        let slug = profile
            .get("slug")
            .and_then(Value::as_str)
            .unwrap_or("")
            .to_string();
        let photos = photo_set(root, &slug, Some(&profile));
        items.push(RosterItem {
            slug,
            name: profile
                .get("name")
                .and_then(Value::as_str)
                .unwrap_or("")
                .to_string(),
            age_years: profile
                .get("vitals")
                .and_then(|vitals| vitals.get("age_years"))
                .and_then(Value::as_i64),
            residence: profile
                .get("vitals")
                .and_then(|vitals| vitals.get("current_residence"))
                .and_then(Value::as_str)
                .unwrap_or("")
                .to_string(),
            review_status: profile
                .get("review_status")
                .and_then(Value::as_str)
                .unwrap_or("")
                .to_string(),
            priority: priority_for(&flags),
            flag_count: flags.len(),
            flags,
            thumbnail: photos.thumbnail,
            author_count: photos.author.len(),
            personality: profile
                .get("personality")
                .and_then(Value::as_str)
                .unwrap_or("")
                .to_string(),
        });
    }
    items.sort_by(|left, right| {
        left.priority
            .cmp(&right.priority)
            .then(right.flag_count.cmp(&left.flag_count))
            .then(left.slug.cmp(&right.slug))
    });
    Ok(items)
}

async fn roster(State(state): State<Arc<AppState>>) -> Result<Json<Vec<RosterItem>>, StatusCode> {
    let root = state.hub_root.clone();
    let items = tokio::task::spawn_blocking(move || load_roster(&root))
        .await
        .map_err(|_| StatusCode::INTERNAL_SERVER_ERROR)??;
    Ok(Json(items))
}

async fn profile(
    State(state): State<Arc<AppState>>,
    Path(slug): Path<String>,
) -> Result<Json<ProfilePayload>, StatusCode> {
    let root = state.hub_root.clone();
    let payload = tokio::task::spawn_blocking(move || {
        let profile = load_profile(&root, &slug)?;
        let flags = flags_for(&profile);
        Ok::<_, StatusCode>(ProfilePayload {
            priority: priority_for(&flags),
            flags,
            photos: photo_set(&root, &slug, Some(&profile)),
            analysis: load_analysis(&root, &slug),
            profile,
        })
    })
    .await
    .map_err(|_| StatusCode::INTERNAL_SERVER_ERROR)??;
    Ok(Json(payload))
}

fn etag_for(path: &FsPath) -> Option<String> {
    let meta = fs::metadata(path).ok()?;
    let mtime = meta
        .modified()
        .ok()?
        .duration_since(UNIX_EPOCH)
        .ok()?
        .as_secs();
    Some(format!("\"{:x}-{:x}\"", meta.len(), mtime))
}

async fn media_response(
    path: PathBuf,
    req_headers: &HeaderMap,
) -> Result<Response, StatusCode> {
    let etag = etag_for(&path);
    if let (Some(tag), Some(inm)) = (
        etag.as_deref(),
        req_headers.get(header::IF_NONE_MATCH).and_then(|v| v.to_str().ok()),
    ) {
        if inm == tag {
            return Response::builder()
                .status(StatusCode::NOT_MODIFIED)
                .header(header::ETAG, tag)
                .header(header::CACHE_CONTROL, "private, max-age=86400")
                .body(Body::empty())
                .map_err(|_| StatusCode::INTERNAL_SERVER_ERROR);
        }
    }
    let (mime, _) = sniff_media(&path).ok_or(StatusCode::UNSUPPORTED_MEDIA_TYPE)?;
    let bytes = tokio::fs::read(&path)
        .await
        .map_err(|_| StatusCode::NOT_FOUND)?;
    let mut builder = Response::builder()
        .header(header::CONTENT_TYPE, mime)
        .header(header::CACHE_CONTROL, "private, max-age=86400");
    if let Some(tag) = etag {
        builder = builder.header(header::ETAG, tag);
    }
    builder
        .body(Body::from(bytes))
        .map_err(|_| StatusCode::INTERNAL_SERVER_ERROR)
}

async fn thumb(
    State(state): State<Arc<AppState>>,
    Path(slug): Path<String>,
    headers: HeaderMap,
) -> Result<Response, StatusCode> {
    let profile = load_profile(&state.hub_root, &slug).ok();
    let src = thumb_path(&state.hub_root, &slug, profile.as_ref()).ok_or(StatusCode::NOT_FOUND)?;
    let chosen = thumb_cache_path(&state.hub_root, &slug, &src).unwrap_or(src);
    media_response(chosen, &headers).await
}

async fn author_photo(
    State(state): State<Arc<AppState>>,
    Path((slug, name)): Path<(String, String)>,
    Query(query): Query<MediaQuery>,
    headers: HeaderMap,
) -> Result<Response, StatusCode> {
    let profile = load_profile(&state.hub_root, &slug).ok();
    let src =
        author_path(&state.hub_root, &slug, &name, profile.as_ref()).ok_or(StatusCode::NOT_FOUND)?;
    let want_thumb = matches!(query.thumb.as_deref(), Some("1" | "true"));
    let chosen = if want_thumb {
        thumb_cache_path(&state.hub_root, &slug, &src).unwrap_or(src)
    } else {
        src
    };
    media_response(chosen, &headers).await
}

fn notes_dir(root: &FsPath) -> PathBuf {
    root.join("docs").join("rly").join("hitl_notes")
}

fn valid_note_slug(slug: &str) -> bool {
    photos::valid_slug(slug)
}

async fn get_notes(
    State(state): State<Arc<AppState>>,
    Path(slug): Path<String>,
) -> Result<String, StatusCode> {
    if !valid_note_slug(&slug) {
        return Err(StatusCode::BAD_REQUEST);
    }
    let path = notes_dir(&state.hub_root).join(format!("{slug}.txt"));
    if !path.exists() {
        return Ok(String::new());
    }
    tokio::fs::read_to_string(path)
        .await
        .map_err(|_| StatusCode::INTERNAL_SERVER_ERROR)
}

async fn put_notes(
    State(state): State<Arc<AppState>>,
    Path(slug): Path<String>,
    body: String,
) -> Result<StatusCode, StatusCode> {
    if !valid_note_slug(&slug) {
        return Err(StatusCode::BAD_REQUEST);
    }
    let dir = notes_dir(&state.hub_root);
    tokio::fs::create_dir_all(&dir)
        .await
        .map_err(|_| StatusCode::INTERNAL_SERVER_ERROR)?;
    tokio::fs::write(dir.join(format!("{slug}.txt")), body)
        .await
        .map_err(|_| StatusCode::INTERNAL_SERVER_ERROR)?;
    Ok(StatusCode::NO_CONTENT)
}

async fn health() -> &'static str {
    "ok"
}

#[tokio::main]
async fn main() {
    let hub_root = hub_root();
    let dist = hub_root.join("apps").join("rly-hitl").join("dist");
    let state = Arc::new(AppState { hub_root });
    let mut app = Router::new()
        .route("/api/health", get(health))
        .route("/api/roster", get(roster))
        .route("/api/profiles/{slug}", get(profile))
        .route("/api/media/{slug}/thumb", get(thumb))
        .route("/api/media/{slug}/author/{name}", get(author_photo))
        .route("/api/notes/{slug}", get(get_notes).put(put_notes))
        .layer(CorsLayer::permissive())
        .with_state(state);

    if dist.join("index.html").exists() {
        app = app.fallback_service(
            ServeDir::new(&dist).not_found_service(ServeFile::new(dist.join("index.html"))),
        );
    }

    let port = env::var("RLY_HITL_PORT")
        .ok()
        .and_then(|value| value.parse().ok())
        .unwrap_or(8788);
    let addr = SocketAddr::from(([127, 0, 0, 1], port));
    println!("RLY HITL viewer API on http://{addr}");
    let listener = tokio::net::TcpListener::bind(addr)
        .await
        .expect("bind HITL port");
    axum::serve(listener, app).await.expect("serve HITL API");
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn analysis_sidecar_loads_asha_and_rejects_path_escape() {
        let root = hub_root();
        let path = analysis_path(&root, "asha").expect("asha sidecar path");
        assert_eq!(
            path.file_name().and_then(|name| name.to_str()),
            Some("asha.json")
        );
        let normalized = path.to_string_lossy().replace('\\', "/");
        assert!(
            normalized.ends_with("docs/rly/analysis/characters/asha.json"),
            "unexpected sidecar path: {normalized}"
        );

        let history = load_analysis(&root, "asha").expect("real asha sidecar");
        assert_eq!(
            history.get("schema").and_then(Value::as_str),
            Some("rly.character_analysis_history.v1")
        );
        assert_eq!(history.get("slug").and_then(Value::as_str), Some("asha"));

        for escaped in ["../asha", "asha/../phoenix", "..\\asha", "asha.json", ""] {
            assert!(
                analysis_path(&root, escaped).is_none(),
                "path escape should be rejected: {escaped}"
            );
            assert!(load_analysis(&root, escaped).is_none());
        }

        assert!(load_analysis(&root, "nosuchcharactersidecar").is_none());

        let mut bad = history.clone();
        bad["canon_overwrite"] = Value::Bool(true);
        assert!(!analysis_history_ok(&bad, "asha"));
        bad["canon_overwrite"] = Value::Bool(false);
        bad["slug"] = Value::String("bea".to_string());
        assert!(!analysis_history_ok(&bad, "asha"));
    }

    #[test]
    fn analysis_history_rejects_null_and_incomplete_passes() {
        let root = hub_root();
        let history = load_analysis(&root, "asha").expect("real asha sidecar");
        assert!(analysis_history_ok(&history, "asha"));

        let mut null_pass = history.clone();
        null_pass["passes"] = serde_json::json!([null]);
        assert!(!analysis_history_ok(&null_pass, "asha"));

        let mut missing_pass_id = history.clone();
        missing_pass_id["passes"] = serde_json::json!([{
            "kind": "holistic_body_hypothesis",
            "source": "docs/rly/population_alignment.json",
            "status": "estimated_hypothesis",
            "finding": {}
        }]);
        assert!(!analysis_history_ok(&missing_pass_id, "asha"));

        let mut missing_kind = history.clone();
        missing_kind["passes"] = serde_json::json!([{
            "pass_id": "population_alignment.v1",
            "source": "docs/rly/population_alignment.json",
            "status": "estimated_hypothesis",
            "finding": {}
        }]);
        assert!(!analysis_history_ok(&missing_kind, "asha"));

        let mut empty_required = history.clone();
        empty_required["passes"] = serde_json::json!([{
            "pass_id": "",
            "kind": "holistic_body_hypothesis",
            "source": "docs/rly/population_alignment.json",
            "status": "estimated_hypothesis",
            "finding": {}
        }]);
        assert!(!analysis_history_ok(&empty_required, "asha"));

        let mut missing_finding = history.clone();
        missing_finding["passes"] = serde_json::json!([{
            "pass_id": "population_alignment.v1",
            "kind": "holistic_body_hypothesis",
            "source": "docs/rly/population_alignment.json",
            "status": "estimated_hypothesis"
        }]);
        assert!(!analysis_history_ok(&missing_finding, "asha"));

        let mut mixed = history.clone();
        mixed["passes"] = serde_json::json!([
            history["passes"][0].clone(),
            null
        ]);
        assert!(!analysis_history_ok(&mixed, "asha"));
    }
}
