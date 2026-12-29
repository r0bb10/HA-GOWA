# Send a PNG with GOWA

The `gowa.send_image` action uploads a local PNG to GOWA's `/send/image`
endpoint as multipart form data. Existing text and notify actions are unchanged.

## Fields

| Field | Required | Default | Description |
|---|---|---|---|
| `phone` | Yes | — | Recipient number, normalized just like `gowa.send_message`. National numbers require a default country in the integration options. |
| `image_path` | Yes | — | Absolute PNG path under `/share/turni/`, as seen by **Home Assistant Core**, not by the remote GOWA container. |
| `caption` | No | Empty | Text accompanying the image. |
| `compress` | No | `false` | Ask GOWA to compress the image, matching the old n8n flow's default. |
| `hd` | No | `false` | Request HD; sends `hd=true` and **omits** `compress`, even if compression was selected. |
| `config_entry_id` | No | Single loaded connection | Required when multiple GOWA connections are loaded. |

Files must be readable regular files with a `.png` extension (case-insensitive)
and a PNG signature, no larger than **10 MiB (10,485,760 bytes)**.
Subdirectories are allowed. Relative paths, `..` components, symlinks in any
path component (even symlinks pointing inside the allowed directory), directories,
devices, sockets, and pipes are rejected. Reads are bounded and run outside the
event loop; path components are opened without following symlinks.
The action does not create `/share/turni/` or download images from URLs.
Only place images you intend to send in this directory.

## Example

In an automation or script's YAML editor, use:

```yaml
- action: gowa.send_image
  data:
    phone: "+12025550123"
    image_path: "/share/turni/turni.png"
    caption: "Updated shifts"
    compress: false
  response_variable: image_result
```

For HD, use `hd: true`; `compress` is then ignored.
`response_variable` is optional. When requested, the response is:

```yaml
message_id: "accepted-message-id"
status: accepted
```

Accepted means GOWA acknowledged the send, **not** that WhatsApp delivered or
read it.

## Connection and failures

Image sends use the same credentials, selected GOWA device, phone normalization,
60-second send timeout, and per-connection lock as text and recipient notify
sends. That lock also applies across integration reloads. Different connections
can send independently.

Invalid paths or files are rejected locally before an upload. Confirmed API
rejections use the existing send-failed error. Timeouts, interrupted connections,
ambiguous gateway responses, or missing message confirmations use the existing
unknown-outcome error: the image may already have been sent.
**No send is automatically retried**, including with different HD or compression
settings. Check GOWA or WhatsApp before manually retrying an uncertain send.

## HD compatibility verification

On 2026-12-21, a read-only `/app/info` request to the configured production
server reported **GOWA v10.8.0**. Its
[versioned API specification](https://github.com/aldinokemal/go-whatsapp-web-multidevice/blob/v10.8.0/docs/openapi.yaml)
documents `hd` on `/send/image` as an HD rendition with maximum edge 2560px,
overriding compression. The integration therefore exposes HD, defaulting to off.
This was verified without sending an image. Other servers must support this
field before HD is used; there is no automatic compatibility resend.
