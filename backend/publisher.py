"""Ijtimoiy tarmoqlarga joylash — FAQAT ega "Qarorlar markazi"da tasdiqlagandan keyin chaqiriladi.

Instagram (Graph API, Business/Creator akkaunt + Facebook sahifa):
  IG_USER_ID, IG_ACCESS_TOKEN — media ommaviy URL bo'lishi shart (masalan Higgsfield natija havolasi).
YouTube (Data API v3, OAuth):
  YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN — media .mp4 ommaviy URL; YT_PRIVACY (standart: public).
Kalitlar bo'lmasa — post "qo'lda joylash uchun tayyor" holatiga o'tadi (matn va media nusxa olinadi).
Eslatma: bu kod haqiqiy akkauntlarda hali sinalmagan — birinchi postni nazorat ostida qiling."""
import json
import os
import tempfile
import urllib.parse
import urllib.request

GRAPH = "https://graph.facebook.com/v21.0"
TIMEOUT = 60


def channels_status() -> dict:
    return {
        "instagram": bool(os.getenv("IG_USER_ID") and os.getenv("IG_ACCESS_TOKEN")),
        "youtube": bool(os.getenv("YT_CLIENT_ID") and os.getenv("YT_CLIENT_SECRET") and os.getenv("YT_REFRESH_TOKEN")),
    }


def _post_form(url: str, data: dict) -> dict:
    req = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode(), method="POST")
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return json.loads(r.read())


def _instagram(ap: dict) -> tuple[str, str]:
    uid, token = os.environ["IG_USER_ID"], os.environ["IG_ACCESS_TOKEN"]
    url = ap["media_url"]
    is_video = url.lower().split("?")[0].endswith((".mp4", ".mov"))
    data = {"caption": ap["content"], "access_token": token}
    data.update({"media_type": "REELS", "video_url": url} if is_video else {"image_url": url})
    creation = _post_form(f"{GRAPH}/{uid}/media", data)["id"]
    if is_video:  # video qayta ishlanishini kutish
        import time
        for _ in range(30):
            with urllib.request.urlopen(f"{GRAPH}/{creation}?fields=status_code&access_token={token}", timeout=TIMEOUT) as r:
                if json.loads(r.read()).get("status_code") == "FINISHED":
                    break
            time.sleep(5)
    media_id = _post_form(f"{GRAPH}/{uid}/media_publish", {"creation_id": creation, "access_token": token})["id"]
    return "published", f"Instagram'ga joylandi (media id {media_id})."


def _youtube(ap: dict) -> tuple[str, str]:
    tok = _post_form("https://oauth2.googleapis.com/token", {
        "client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
        "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"})["access_token"]
    with tempfile.NamedTemporaryFile(suffix=".mp4") as f:
        with urllib.request.urlopen(ap["media_url"], timeout=TIMEOUT) as r:
            f.write(r.read())
        f.flush()
        video = open(f.name, "rb").read()
    meta = {"snippet": {"title": ap["title"][:100], "description": ap["content"][:4900], "categoryId": "27"},
            "status": {"privacyStatus": os.getenv("YT_PRIVACY", "public"), "selfDeclaredMadeForKids": False,
                       "containsSyntheticMedia": True}}  # AI-kontent YouTube qoidasiga ko'ra belgilanadi
    boundary = "aikorxona-boundary"
    body = (f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{json.dumps(meta)}\r\n"
            f"--{boundary}\r\nContent-Type: video/mp4\r\n\r\n").encode() + video + f"\r\n--{boundary}--".encode()
    req = urllib.request.Request("https://www.googleapis.com/upload/youtube/v3/videos?uploadType=multipart&part=snippet,status",
                                 data=body, method="POST",
                                 headers={"Authorization": f"Bearer {tok}", "Content-Type": f"multipart/related; boundary={boundary}"})
    with urllib.request.urlopen(req, timeout=300) as r:
        vid = json.loads(r.read())["id"]
    return "published", f"YouTube'ga joylandi: https://youtu.be/{vid}"


def publish(ap: dict) -> tuple[str, str]:
    """(status, natija matni). status: published | ready | failed"""
    ch = ap.get("channel")
    ok = channels_status()
    if ch not in ok or not ok[ch]:
        return "ready", "Tasdiqlandi. Kanal ulanmagan — matn va mediani nusxa olib, qo'lda joylang."
    if not ap.get("media_url"):
        return "ready", "Tasdiqlandi, lekin media havolasi yo'q. Avval Lola (Higgsfield) bilan rasm/video yarating, keyin qo'lda joylang."
    try:
        return _instagram(ap) if ch == "instagram" else _youtube(ap)
    except Exception as e:  # noqa: BLE001
        return "failed", f"Joylashda xato: {e}. Matn saqlangan — qo'lda joylashingiz mumkin."
