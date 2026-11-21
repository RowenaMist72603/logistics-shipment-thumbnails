import base64
import os
import time
from dataclasses import dataclass
from typing import Any

class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(f"Infrai request failed: {code}")
        self.code = code
        self.detail = detail
        self.status = status


@dataclass(frozen=True)
class ShipmentEvent:
    shipment_id: str
    event_type: str
    proof_of_delivery: bytes | None = None


@dataclass(frozen=True)
class ThumbnailRequest:
    shipment_id: str
    image: bytes
    filename: str
    width: int = 640
    height: int = 480


class InfraiClient:
    def __init__(self, key: str, base_url="https://api.infrai.cc/v1"):
        import requests

        self.key = key
        self.base_url = base_url.rstrip("/")
        self.session = requests.Session()
        self.session.headers.update({"Authorization": f"Bearer {key}"})

    def _request(self, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        for attempt in range(4):
            response = self.session.request(method=method, url=f"{self.base_url}{path}", json=body)
            envelope = response.json()
            if envelope.get("ok"):
                return envelope["data"]
            if response.status_code == 429 and attempt < 3:
                retry_after = response.headers.get("Retry-After")
                delay = float(retry_after) if retry_after else 2**attempt
                time.sleep(delay)
                continue
            error = envelope.get("error", {})
            raise InfraiError(error.get("code", "REQUEST_REJECTED"), error, response.status_code)
        raise InfraiError("REQUEST_REJECTED", {}, 429)

    def ensure_bucket(self, bucket: str) -> None:
        self._request("POST", "/storage/bucket/create", {"name": bucket})

    def upload(self, image: bytes, filename: str) -> str:
        data = self._request("POST", "/image/upload", {
            "file": base64.b64encode(image).decode("ascii"),
            "filename": filename,
        })
        return str(data["image_id"])

    def resize(self, image_id: str, width: int, height: int) -> dict[str, Any]:
        data = self._request("POST", "/image/resize", {
            "image": {"image_id": image_id},
            "width": width,
            "height": height,
            "fit": "cover",
            "enlarge": False,
            "format": "webp",
            "store": True,
        })
        return data

    def store_thumbnail(self, bucket: str, key: str, image_url: str) -> None:
        import requests

        # Asset URLs and presigned URLs do not use the API bearer token.
        if image_url.startswith("data:"):
            metadata, encoded = image_url.split(",", 1)
            if not metadata.endswith(";base64"):
                raise ValueError("Expected a base64 image data URL")
            image_bytes = base64.b64decode(encoded, validate=True)
        else:
            image = requests.get(image_url)
            image.raise_for_status()
            image_bytes = image.content
        target = self._request("POST", f"/storage/object/presign/{bucket}/{key}", {
            "op": "put",
            "expires_seconds": 900,
            "content_type": "image/webp",
        })
        response = requests.put(target["url"], data=image_bytes,
                                headers={"Content-Type": "image/webp"})
        response.raise_for_status()

    def signed_thumbnail(self, bucket: str, key: str) -> str:
        data = self._request("POST", f"/storage/object/presign/{bucket}/{key}", {
            "op": "get",
            "expires_seconds": 900,
            "response_disposition": "inline",
        })
        return str(data["url"])


def make_thumbnail(event: ShipmentEvent, request: ThumbnailRequest, client: InfraiClient, bucket: str) -> str | None:
    if event.shipment_id != request.shipment_id or event.event_type == "exception":
        return None
    source_id = client.upload(request.image, request.filename)
    thumbnail = client.resize(source_id, request.width, request.height)
    key = f"{request.shipment_id}/{thumbnail['image_id']}.webp"
    client.store_thumbnail(bucket, key, thumbnail["url"])
    return client.signed_thumbnail(bucket, key)


def client_from_environment() -> InfraiClient:
    key = os.environ["INFRAI_API_KEY"]
    return InfraiClient(key)


if __name__ == "__main__":
    shipment = ShipmentEvent("SHP-1042", "delivered", b"pod-bytes")
    image = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk"
        "YAAAAAYAAjCB0C8AAAAASUVORK5CYII="
    )
    request = ThumbnailRequest("SHP-1042", image, "delivery.png")
    api = client_from_environment()
    api.ensure_bucket("logistics-thumbnails")
    print(make_thumbnail(shipment, request, api, "logistics-thumbnails"))
