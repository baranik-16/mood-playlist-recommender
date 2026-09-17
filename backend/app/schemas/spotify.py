from pydantic import BaseModel, Field


class SpotifyStatusResponse(BaseModel):
    configured: bool
    connected: bool
    display_name: str | None = None
    account_id: str | None = None


class SpotifyConnectResponse(BaseModel):
    authorize_url: str


class SpotifyResolvedTrack(BaseModel):
    recommendation_item_id: str
    spotify_track_id: str
    spotify_uri: str
    spotify_url: str


class SpotifyResolutionResponse(BaseModel):
    recommendation_id: str
    tracks: list[SpotifyResolvedTrack]
    unresolved_item_ids: list[str] = Field(default_factory=list)


class SpotifyPlaylistExportRequest(BaseModel):
    recommendation_id: str
    name: str | None = Field(default=None, min_length=1, max_length=100)
    public: bool = False


class SpotifyPlaylistExportResponse(BaseModel):
    playlist_id: str
    playlist_name: str
    playlist_url: str
    exported_count: int
    tracks: list[SpotifyResolvedTrack]
    unresolved_item_ids: list[str] = Field(default_factory=list)
