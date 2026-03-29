import os
import json
import time
import base64
import ssl
import urllib.request
import urllib.error
from urllib.parse import urljoin

# ======================
# Config
# ======================
JIRA_BASE_URL = "https://jira-centene.atlassian.net"
JIRA_EMAIL = "enter jira email here" # This is the username for account being used to enter jira cloud
JIRA_API_TOKEN = "token" # This acts as the password and is generated from jira cloud

ISSUES_FILE = "fsit-test.txt" # Input file with list of jira issues who's attachments are to be downloaded 
OUTPUT_DIR = "attachments" # Directory name where attachments are output to 
LOG_FILE_PATH = "script-run-log.txt" # Log file output - Logs written during script execution

MAX_RETRIES = 5
BACKOFF_FACTOR = 2

# ======================
# Auth Header
# ======================

token = f"{JIRA_EMAIL}:{JIRA_API_TOKEN}"
encoded_token = base64.b64encode(token.encode()).decode()

HEADERS = {
    "Authorization": f"Basic {encoded_token}",
    "Accept": "application/json",
}

SSL_CONTEXT = ssl.create_default_context()

# ======================
# Helpers
# ======================

def my_logger(text_out):
    with open(LOG_FILE_PATH, "a") as f:
        print(text_out, file=f)
    print(text_out)
   
# read_issue_ids function
# Read issue id's from input file and return list
def read_issue_ids(filename):
    with open(filename, "r") as f:
        return [line.strip() for line in f if line.strip()]

# request_with_retries function
# Send api request to jira cloud backend
def request_with_retries(req):
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            return urllib.request.urlopen(req, context=SSL_CONTEXT)

        except Exception as e:
            wait = BACKOFF_FACTOR ** attempt
            my_logger(f"  Retry {attempt}/{MAX_RETRIES} after {wait}s (ERROR: {e})")
            time.sleep(wait)

    raise RuntimeError("Max retries exceeded")

# get_attachments function
# Make request call to get list of attachment urls for given issue id
def get_attachments(issue_id):
    url = urljoin(JIRA_BASE_URL, f"/rest/api/3/issue/{issue_id}?fields=attachment")
    req = urllib.request.Request(url, headers=HEADERS, method="GET")

    with request_with_retries(req) as resp:
        data = json.loads(resp.read().decode())
        return data["fields"].get("attachment", [])

# download_attachment function
# Make request call to download attachment and save in OUTPUT_DIR in a folder named for the issue id
def download_attachment(issue_id, attachment):
    issue_dir = os.path.join(OUTPUT_DIR, issue_id)
    os.makedirs(issue_dir, exist_ok=True)

    filename = attachment["filename"]
    download_url = attachment["content"]

    req = urllib.request.Request(download_url, headers=HEADERS, method="GET")

    with request_with_retries(req) as resp:
        filepath = os.path.join(issue_dir, filename)
        with open(filepath, "wb") as f:
            while True:
                chunk = resp.read(8192)
                if not chunk:
                    break
                f.write(chunk)

    my_logger(f"Downloaded: {issue_id}/{filename}")
   
   
# ======================
# Main
# ======================

def main():
    issue_ids = read_issue_ids(ISSUES_FILE)
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    for issue_id in issue_ids:
        my_logger(f"\nProcessing {issue_id}")

        try:
            attachments = get_attachments(issue_id)

            if not attachments:
                my_logger(" No attachments")
                continue

            for attachment in attachments:
                download_attachment(issue_id, attachment)

        except Exception as e:
            my_logger(f"  Failed {issue_id}: {e}")

if __name__ == "__main__":
    main()
