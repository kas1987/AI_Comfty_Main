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
