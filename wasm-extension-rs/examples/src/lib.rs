#![no_main]

use moosync_edk::{
    api::{
        get_current_song, register_extension, Accounts, ContextMenu, DatabaseEvents, Extension,
        PlayerEvents, PlayerProvider, PreferenceEvents, Provider,
    },
    info,
    types::{
        GetCurrentSongRequest, RequestedSearchResultRequest, RequestedSearchResultResponse,
        ScrobbleRequest,
    },
    MoosyncResult,
};

// ANCHOR: first_extension
struct SampleExtension;

// Implement every service trait (unused traits use default no-op methods)
impl Extension for SampleExtension {}
impl Accounts for SampleExtension {}
impl ContextMenu for SampleExtension {}
impl PlayerEvents for SampleExtension {}
impl DatabaseEvents for SampleExtension {}
impl PreferenceEvents for SampleExtension {}
impl PlayerProvider for SampleExtension {}

impl Provider for SampleExtension {
// ANCHOR: provider
    // Invoked by Moosync when PROVIDER_SCOPES.SEARCH is enabled in BUILD
    fn requested_search_result(
        &self,
        req: RequestedSearchResultRequest,
    ) -> MoosyncResult<RequestedSearchResultResponse> {
        info!("Search requested for query: {}", req.query);

        let url = format!("https://api.example.com/v1/search?q={}&type=track", req.query);
        let resp = moosync_edk::http::get(&url, None)?;
        if resp.is_success() {
            info!("Search API response: {}", resp.text().unwrap_or_default());
        }

        Ok(RequestedSearchResultResponse {
            songs: vec![],
            artists: vec![],
            playlists: vec![],
            albums: vec![],
        })
    }
// ANCHOR_END: provider

// ANCHOR: api_usage
    // Query Moosync host state for the currently playing song
    fn scrobble(&self, _req: ScrobbleRequest) -> MoosyncResult<()> {
        let resp = get_current_song(GetCurrentSongRequest {})?;
        if let Some(song) = resp.song.and_then(|s| s.song).and_then(|i| i.title) {
            info!("Currently playing song: {}", song);
        }
        Ok(())
    }
// ANCHOR_END: api_usage
}

// Export `init` and register your extension struct once at startup
#[unsafe(no_mangle)]
pub extern "C" fn init() {
    info!("Initializing SampleExtension");
    register_extension(Box::new(SampleExtension)).unwrap();
    info!("Initialized SampleExtension");
}
// ANCHOR_END: first_extension
