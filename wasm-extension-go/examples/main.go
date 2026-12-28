package main

import (
	extensions "github.com/moosync/moosync/types/extensions"
	songs "github.com/moosync/moosync/types/songs"

	"github.com/Moosync/extensions-sdk/wasm-extension-go/pkg/api"
)

// ANCHOR: first_extension
type SampleExtension struct{}

// Export `entry` and register your extension struct once at startup
//go:wasmexport entry
func entry() {
	extension := &SampleExtension{}
	api.RegisterExtension(extension)
}

// Keep an empty main() so the Go WASI binary links cleanly
func main() {}
// ANCHOR_END: first_extension

// ANCHOR: provider
// Invoked by Moosync when PROVIDER_SCOPES.SEARCH is enabled in BUILD
func (s *SampleExtension) RequestedSearchResult(req *extensions.RequestedSearchResultRequest) (*extensions.RequestedSearchResultResponse, error) {
	api.LogInfo("Search called with query: %s", req.GetQuery())

	url := "https://api.example.com/v1/search?q=" + req.GetQuery() + "&type=track"
	resp, err := api.HttpGet(url, nil)
	if err != nil {
		return nil, err
	}
	if resp.OK() {
		api.LogInfo("Search response: %s", resp.Text())
	}

	return &extensions.RequestedSearchResultResponse{
		Songs:     []*songs.Song{},
		Playlists: []*songs.Playlist{},
		Artists:   []*songs.Artist{},
		Albums:    []*songs.Album{},
	}, nil
}
// ANCHOR_END: provider

// ANCHOR: api_usage
// Query Moosync host state for the currently playing song
func (s *SampleExtension) Scrobble(req *extensions.ScrobbleRequest) error {
	songResp, err := api.GetCurrentSong(&extensions.GetCurrentSongRequest{})
	if err != nil {
		return err
	}
	if songResp != nil && songResp.GetSong() != nil && songResp.GetSong().GetSong() != nil {
		api.LogInfo("Currently playing song: %s", songResp.GetSong().GetSong().GetTitle())
	}
	return nil
}
// ANCHOR_END: api_usage
