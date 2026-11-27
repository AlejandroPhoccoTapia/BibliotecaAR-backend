"""Read-only deployment check for the article evidence.

Checks the published frontend, a public chapter response and its public files.
It never prints or stores response bodies, tokens or complete media URLs.
"""

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


def check(url, method="GET", headers=None, parse_json=False):
    request = Request(url, method=method, headers=headers or {})
    try:
        with urlopen(request, timeout=20) as response:
            content = response.read() if parse_json else None
            result = {"status": response.status}
            if parse_json:
                result["json"] = json.loads(content)
            if method == "OPTIONS":
                result["allow_origin"] = response.headers.get(
                    "Access-Control-Allow-Origin"
                )
            return result
    except HTTPError as exc:
        exc.close()
        return {"status": exc.code}
    except (URLError, TimeoutError, OSError, ValueError) as exc:
        return {"status": type(exc).__name__}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--frontend-url", required=True)
    parser.add_argument("--qr-code", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    backend = args.base_url.rstrip("/")
    frontend = args.frontend_url.rstrip("/")
    if any(urlsplit(origin).scheme != "https" for origin in (backend, frontend)):
        parser.error("Both origins must use HTTPS.")

    scene_url = f"{backend}/api/unity/scenes/{args.qr_code}/"
    frontend_result = check(frontend + "/")
    auth_result = check(backend + "/api/auth/me/", parse_json=True)
    scene_result = check(scene_url, parse_json=True)
    cors_result = check(
        scene_url, method="OPTIONS", headers={
            "Origin": frontend, "Access-Control-Request-Method": "GET",
        },
    )
    scene = scene_result.pop("json", {})
    auth = auth_result.pop("json", {})
    assets = {}
    for field in ("qr_image_url", "glb_model_url", "audio_url", "cover_url"):
        asset_url = scene.get(field)
        assets[field] = (
            {"present": True, "host": urlsplit(asset_url).hostname,
             **check(asset_url, method="HEAD")}
            if asset_url else {"present": False}
        )
    result = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "backend_origin": backend,
        "frontend_origin": frontend,
        "frontend": frontend_result,
        "auth_me": {
            **auth_result, "unauthenticated": auth.get("is_authenticated") is False,
        },
        "published_scene": {
            **scene_result, "qr_matches": scene.get("qr_code") == args.qr_code,
            "has_title": bool(scene.get("title")),
        },
        "cors_preflight": cors_result,
        "public_assets": assets,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    if (
        frontend_result.get("status") != 200
        or auth_result.get("status") != 200
        or not result["auth_me"]["unauthenticated"]
        or scene_result.get("status") != 200
        or not result["published_scene"]["qr_matches"]
        or not result["published_scene"]["has_title"]
        or cors_result.get("status") != 200
        or cors_result.get("allow_origin") != frontend
        or any(asset.get("status") != 200 for asset in assets.values() if asset["present"])
    ):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
