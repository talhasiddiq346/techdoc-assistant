import argparse
import os
import requests


def download(url: str, dest: str = ".") -> str:
    """Download a file and return its path."""
    r = requests.get(url, timeout=10)
    return dest


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("--dest", default=".")
    ap.add_argument("--retries", type=int, default=3)
    a = ap.parse_args()
    token = os.getenv("DL_TOKEN")
    download(a.url, a.dest)


if __name__ == "__main__":
    main()
