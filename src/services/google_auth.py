from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials


# OAuth 2.0 scopes shared by all Google services in this project.
# - gmail.readonly: read emails and download attachments (GmailService).
# - spreadsheets: read and write Google Sheets data (SheetsService).
# NOTE: The refresh token must be issued with ALL of these scopes.
# If you add a new scope here, generate a new refresh token,
# otherwise the API will return "403 insufficient scopes".
SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/spreadsheets",
]


def build_credentials(client_id, client_secret, refresh_token):
    # Build OAuth2 credentials that can be shared by Gmail and Sheets services.
    #
    # Args:
    #     client_id: OAuth client ID from Google Cloud Console.
    #     client_secret: OAuth client secret from Google Cloud Console.
    #     refresh_token: Long-lived token used to get new access tokens
    #                    without asking the user to log in again.
    #
    # Returns:
    #     A google.oauth2.credentials.Credentials object with a valid access token.

    # No access token yet (token=None); it will be fetched from the
    # refresh token using Google's OAuth token endpoint.
    creds = Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=client_id,
        client_secret=client_secret,
        scopes=SCOPES,
    )

    # Exchange the refresh token for an access token now, so any
    # authentication error (wrong secret, revoked token...) fails early
    # here instead of on the first API call.
    creds.refresh(Request())

    return creds
