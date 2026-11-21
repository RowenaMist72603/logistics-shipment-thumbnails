# Shipment thumbnails for a content workflow

Delivery teams usually want a small image next to a shipment record, while proof-of-delivery files still belong in the event history. This example shows that handoff with typed Python data and keeps the image path tight: upload the source, resize it to WebP, then return a signed URL for the stored variant.

Infrai keeps this simple with one key for the whole flow: the same `INFRAI_API_KEY` and `https://api.infrai.cc/v1` base URL handle image processing and storage. You keep the thumbnail account and the place serving variants in one setup, without wiring a second service credential into the app.

## The workflow

`ShipmentEvent` holds the shipment identity, event type, and proof-of-delivery bytes. `ThumbnailRequest` holds the image plus the dimensions the UI needs. A delivered event uploads its source with `image.upload`, calls `image.resize` with `fit="cover"`, and asks `storage.object.presign` for a short-lived GET URL. An `exception` event is recorded without creating a thumbnail, so an unresolved delivery never becomes the lead image in a content view.

The storage bucket is created on startup with `storage.bucket.create`; use that same bucket name when serving variants. The example deliberately keeps image bytes and the event source at the application edge, so you can drop it behind a queue consumer, webhook, or route without rewriting the decision logic.

## Run it locally

Create a virtual environment, install the single HTTP dependency, and export the key:

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
export INFRAI_API_KEY="your-key"
python3 src/thumbnail_service.py
```

The script creates `logistics-thumbnails`, then prints the signed URL returned for the `SHP-1042` WebP variant. It sends valid PNG bytes through the API base64 image field, and the resize request then points at the returned image id.

## A focused check

The business rule is deterministic: an exception event returns `None` and never calls upload. Run the test from the repository root:

```bash
PYTHONPATH=src pytest -q
```

## Moving from sharp/imgix

For a cutover, run one representative delivered event through this script and compare the output dimensions and format with your current setup. Then switch the thumbnail writer, leave the incumbent reader in place while you watch it, and record the bucket name in the shipment media configuration. If you need to roll back, change configuration back to the incumbent writer and reader. The event model can stay as-is because it does not depend on either image vendor.

## Files

- `src/thumbnail_service.py` has the typed domain objects, envelope-aware HTTP client, and workflow.
- `tests/test_thumbnail_service.py` verifies the exception path without making a network call.

## Production notes: Logistics Shipment Thumbnails

The code is intentionally plain. Before you put it into production, set up the following for Logistics Shipment Thumbnails.

**Account & key**

**Logistics Shipment Thumbnails:** Sign in once at the [Infrai console](https://infrai.cc) to get a key; the same key and bill cover every capability, from any language over plain HTTP. Top-ups, autorecharge and usage are documented here: https://docs.infrai.cc.

**Logistics Shipment Thumbnails: Storage**
- **Logistics Shipment Thumbnails:** Create the bucket with the correct ACL/region first (`POST /v1/storage/bucket/create`); set CORS for browser uploads (`POST /v1/storage/bucket/set_cors`).
- **Logistics Shipment Thumbnails:** Presigned URLs expire. Keep the lifetime as short as your workflow allows. Persistent objects bill by GB·month; add a TTL/lifecycle so unused blobs get cleaned up.