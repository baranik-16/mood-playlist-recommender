from pydantic import BaseModel, EmailStr, Field, field_validator


class SignupRequest(BaseModel):
    email: EmailStr
    display_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserResponse(BaseModel):
    id: str
    email: EmailStr
    display_name: str
    preferred_genres: list[str]
    preferred_languages: list[str]
    exploration_default: float

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class UserPreferencesUpdate(BaseModel):
    preferred_genres: list[str] | None = None
    preferred_languages: list[str] | None = None
    exploration_default: float | None = Field(default=None, ge=0, le=1)

    @field_validator("preferred_languages")
    @classmethod
    def validate_languages(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        supported = {"english", "tamil", "telugu", "hindi"}
        normalized: list[str] = []
        for item in value:
            language = item.strip().lower()
            if language not in supported:
                raise ValueError(
                    f"Unsupported music language '{item}'. Supported: English, Tamil, Telugu, Hindi"
                )
            if language not in normalized:
                normalized.append(language)
        return normalized
