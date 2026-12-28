import {
  RequestedSearchResultResponse,
  ScrobbleResponse,
  getApi,
} from "wasm-extension-js";

// ANCHOR: first_extension
// Re-export the command dispatcher required by the Extism host runtime
export { handle_extension_command } from "wasm-extension-js";

// Called once by Moosync at startup to initialize your extension
export function entry(): number {
  const api = getApi();

  // ANCHOR: provider
  // Invoked by Moosync when PROVIDER_SCOPES.SEARCH is enabled in BUILD
  api.on("requestedSearchResult", async (req) => {
    console.log("Search query:", req.query);

    const url = `https://api.example.com/v1/search?q=${encodeURIComponent(req.query)}&type=track`;
    const resp = await api.fetch(url);
    if (resp.ok) {
      const text = await resp.text();
      console.log("Search response:", text);
    }

    return new RequestedSearchResultResponse({
      songs: [],
    });
  });
  // ANCHOR_END: provider

  // ANCHOR: api_usage
  // Query Moosync host state for the currently playing song
  api.on("scrobble", async () => {
    const song = await api.getCurrentSong();
    if (song && song.song && song.song.title) {
      console.log("Currently playing song:", song.song.title);
    }
    return new ScrobbleResponse();
  });
  // ANCHOR_END: api_usage

  console.log("Initialized sample extension");
  return 0;
}
// ANCHOR_END: first_extension
