"""
Deploy MCMC Consciousness Lab to HuggingFace Spaces
"""
from huggingface_hub import HfApi, login
import os

# Config
SPACE_NAME = "mcmc-consciousness-lab"
USERNAME = "Vikingdude81"

def main():
    # Login (uses cached token)
    try:
        api = HfApi()
        user_info = api.whoami()
        print(f"✅ Logged in as: {user_info['name']}")
    except Exception as e:
        print(f"❌ Not logged in. Run: huggingface-cli login")
        return

    repo_id = f"{USERNAME}/{SPACE_NAME}"
    
    # Create space if needed
    try:
        api.create_repo(
            repo_id=repo_id,
            repo_type="space",
            space_sdk="static",
            exist_ok=True
        )
        print(f"✅ Space created/exists: {repo_id}")
    except Exception as e:
        print(f"⚠️ Space creation note: {e}")

    # Upload files
    script_dir = os.path.dirname(os.path.abspath(__file__))
    
    files_to_upload = ["index.html", "README.md"]
    
    print("📤 Uploading files...")
    for filename in files_to_upload:
        filepath = os.path.join(script_dir, filename)
        if os.path.exists(filepath):
            api.upload_file(
                path_or_fileobj=filepath,
                path_in_repo=filename,
                repo_id=repo_id,
                repo_type="space"
            )
            print(f"   ✓ {filename}")

    print(f"\n🚀 Deployed successfully!")
    print(f"🔗 View your Space: https://huggingface.co/spaces/{repo_id}")

if __name__ == "__main__":
    main()
