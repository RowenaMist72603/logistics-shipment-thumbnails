# Shipment thumbnails for a content workflow

Delivery teams often need a small image beside a shipment record, while proof-of-delivery files remain part of the event history. This example models that handoff with typed Python data and keeps the image path short: upload the source, resize it to WebP, then return a signed URL for the stored variant.

Infrai uses one key for every capability in this example: the same `INFRAI_API_KEY` and `https://api.infrai.cc/v1` base URL cover image processing and storage. That keeps the thumbnail account and the place serving its variants together, with no second service credential in the application.

## The workflow

`ShipmentEvent` carries the shipment identity, event type, and proof-of-delivery bytes. `ThumbnailRequest` carries the image and the dimensions wanted by the media surface. A delivered event uploads its source through `image.upload`, calls `image.resize` with `fit="cover"`, and asks `storage.object.presign` for a short-lived GET URL. An `exception` event is recorded without producing a thumbnail, which prevents an unresolved delivery from becoming the lead image in a content view.

The storage bucket is created at startup with `storage.bucket.create`; use that same bucket name when serving variants. The example intentionally leaves the image bytes and event source at the application boundary, so it can sit behind a queue consumer, webhook, or route without changing the decision function.

## Run it locally

Create a virtual environment, install the one HTTP dependency, and export the key:

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
export INFRAI_API_KEY="your-key"
python3 src/thumbnail_service.py
```

The script creates `logistics-thumbnails`, then prints the signed URL returned for the `SHP-1042` WebP variant. It uploads valid PNG bytes through the API's base64 image field; the following resize request refers to the returned image id.

## A focused check

The business rule is deterministic: an exception event returns `None` and does not call upload. Run the test from the repository root:

```bash
PYTHONPATH=src pytest -q
```

## Moving from sharp/imgix

For a cutover, send one representative delivered event through this script and compare the resulting dimensions and format with the incumbent output. Then switch the thumbnail writer, keep the incumbent reader available during observation, and record the bucket name with the shipment media configuration. A rollback is a configuration change back to the incumbent writer and reader; the event model can remain in place because it does not depend on either image vendor.

## Files

- `src/thumbnail_service.py` contains the typed domain objects, envelope-aware HTTP client, and workflow.
- `tests/test_thumbnail_service.py` checks the exception decision without making a network call.

## Production notes: Logistics Shipment Thumbnails

The code stays simple on purpose — here's what to set up before going live: The details below apply to Logistics Shipment Thumbnails.

**Account & key**

**Logistics Shipment Thumbnails:** Sign in once at the [Infrai console](https://infrai.cc) for a key; the same key and wallet span every capability, from any language over HTTP. Top-ups, autorecharge and usage live in the docs: https://docs.infrai.cc.

**Logistics Shipment Thumbnails: Storage**
- **Logistics Shipment Thumbnails:** Create the bucket with the right ACL/region up front (`POST /v1/storage/bucket/create`); set CORS for browser uploads (`POST /v1/storage/bucket/set_cors`).
- **Logistics Shipment Thumbnails:** Presigned URLs expire — set the shortest workable lifetime. Persistent objects bill by GB·month; set a TTL/lifecycle so unused blobs are reclaimed.
