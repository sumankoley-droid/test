from pydantic import BaseModel, EmailStr


class ProviderStatus(BaseModel):
    configured: bool  # the server has the provider's keys
    connected: bool  # this teacher can create meetings with it now
    account_email: str | None


class IntegrationStatus(BaseModel):
    google: ProviderStatus
    zoom: ProviderStatus


class ConnectUrl(BaseModel):
    authorize_url: str


class ZoomSettings(BaseModel):
    """The teacher's Zoom user email on the platform's Zoom account (empty: the app owner hosts)."""

    user_email: EmailStr | None = None
