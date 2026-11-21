from thumbnail_service import InfraiClient, ShipmentEvent, ThumbnailRequest, make_thumbnail


class RecordingClient(InfraiClient):
    def __init__(self):
        pass

    def upload(self, image, filename):
        raise AssertionError("exception events must not upload")


def test_exception_event_skips_thumbnail_creation():
    event = ShipmentEvent("SHP-1042", "exception")
    request = ThumbnailRequest("SHP-1042", b"image", "delivery.jpg")

    result = make_thumbnail(event, request, RecordingClient(), "logistics-thumbnails")

    assert result is None


def test_resize_returns_stored_asset(monkeypatch):
    client = InfraiClient.__new__(InfraiClient)
    monkeypatch.setattr(client, "_request", lambda *args: {
        "image_id": "thumbnail-image", "url": "https://assets.example/thumb.webp", "format": "webp", "width": 640, "height": 480,
    })

    assert client.resize("source-image", 640, 480)["url"] == "https://assets.example/thumb.webp"


def test_delivered_thumbnail_is_stored_before_signing():
    calls = []

    class Client:
        def upload(self, image, filename):
            return "source"

        def resize(self, image_id, width, height):
            return {"image_id": "variant", "url": "https://assets.example/variant"}

        def store_thumbnail(self, bucket, key, url):
            calls.append(("store", bucket, key, url))

        def signed_thumbnail(self, bucket, key):
            assert calls == [("store", bucket, key, "https://assets.example/variant")]
            return "signed-url"

    result = make_thumbnail(ShipmentEvent("SHP", "delivered"),
                            ThumbnailRequest("SHP", b"image", "proof.png"),
                            Client(), "bucket")
    assert result == "signed-url"


def test_store_thumbnail_uploads_decoded_bytes(monkeypatch):
    import requests

    client = InfraiClient.__new__(InfraiClient)
    calls = []

    def presign(method, path, body):
        assert method == "POST"
        assert path == "/storage/object/presign/bucket/SHP/variant.webp"
        assert body["op"] == "put"
        return {"url": "https://storage.example/signed-put"}

    class Response:
        def raise_for_status(self):
            calls.append("checked")

    def put(url, data, headers):
        assert url == "https://storage.example/signed-put"
        assert data == b"webp-bytes"
        assert headers == {"Content-Type": "image/webp"}
        return Response()

    monkeypatch.setattr(client, "_request", presign)
    monkeypatch.setattr(requests, "put", put)
    client.store_thumbnail("bucket", "SHP/variant.webp",
                           "data:image/webp;base64,d2VicC1ieXRlcw==")
    assert calls == ["checked"]
