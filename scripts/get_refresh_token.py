import yaml
from google_auth_oauthlib.flow import InstalledAppFlow
import os

# ✅ Absolute path to your config
CONFIG_PATH = os.path.abspath("/Users/suryeshpandey/Downloads/secret/config/google-ads.yaml")

def load_config(path=CONFIG_PATH):
    with open(path, "r") as f:
        return yaml.safe_load(f)

def main():
    config = load_config()

    CLIENT_ID = config.get("client_id")
    CLIENT_SECRET = config.get("client_secret")
    SCOPES = ["https://www.googleapis.com/auth/adwords"]

    if not CLIENT_ID or not CLIENT_SECRET:
        raise ValueError("❌ Missing client_id or client_secret in YAML config.")

    flow = InstalledAppFlow.from_client_config(
        {
            "installed": {
                "client_id": CLIENT_ID,
                "client_secret": CLIENT_SECRET,
                "redirect_uris": ["http://localhost"],
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token"
            }
        },
        SCOPES,
    )

    print("🌐 Opening browser for Google OAuth login...")
    creds = flow.run_local_server(port=8080, prompt='consent')

    print("\n✅ Your new refresh token:\n")
    print(creds.refresh_token)
    print("\n⚡ Copy this token and paste it into:")
    print(CONFIG_PATH)
    print("\nUnder the `refresh_token:` field.")

if __name__ == "__main__":
    main()
