"""Remove the console password, so that the next visit asks for a new one.

Usage: docker compose exec bridge python reset_password.py && docker compose restart bridge
"""
import os
import sys

from auth import password_file


def main():
    path = password_file(os.environ.get("SETTINGS_PATH"))
    if not path:
        sys.exit("SETTINGS_PATH is not set.")
    if not path.exists():
        print("No password is set.")
        return
    path.unlink()
    print("Password removed. Settings are unchanged.")
    print("Restart the container with: docker compose restart bridge")
    print("Then open the console within 60 minutes and choose a new password.")


if __name__ == "__main__":
    main()
