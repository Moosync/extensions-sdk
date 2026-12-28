from moosync_edk import Extension, http_get, register_extension
from core.types.protos import extensions_pb2

# ANCHOR: first_extension
# Subclass `Extension` and override only the events your extension handles
class SampleExtension(Extension):
    def __init__(self):
        super().__init__()

# ANCHOR: provider
    # Invoked by Moosync when PROVIDER_SCOPES.SEARCH is enabled in BUILD
    def requested_search_result(
        self, req: extensions_pb2.RequestedSearchResultRequest
    ) -> extensions_pb2.RequestedSearchResultResponse:
        print(f"Search query: {req.query}")

        url = f"https://api.example.com/v1/search?q={req.query}&type=track"
        resp = http_get(url)
        if resp.ok:
            print(f"Search response: {resp.text}")

        return extensions_pb2.RequestedSearchResultResponse(
            songs=[],
            artists=[],
            playlists=[],
            albums=[],
        )
# ANCHOR_END: provider

# ANCHOR: api_usage
    # Query Moosync host state for the currently playing song via `self.api`
    def scrobble(self, req: extensions_pb2.ScrobbleRequest):
        song = self.api.get_current_song()
        if song and song.song and song.song.song:
            print(f"Currently playing: {song.song.song.title}")
# ANCHOR_END: api_usage


# Called once by Moosync at startup to register your extension instance
def entry():
    print("Initializing SampleExtension")
    register_extension(SampleExtension())
# ANCHOR_END: first_extension
