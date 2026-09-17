from app.core.security import (
    create_spotify_oauth_state,
    decode_spotify_oauth_state,
    decrypt_secret,
    encrypt_secret,
)


def test_spotify_oauth_state_round_trip():
    state = create_spotify_oauth_state("user-123")
    assert decode_spotify_oauth_state(state) == "user-123"


def test_oauth_token_encryption_round_trip():
    ciphertext = encrypt_secret("super-secret-token")
    assert ciphertext != "super-secret-token"
    assert decrypt_secret(ciphertext) == "super-secret-token"
