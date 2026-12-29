# GOWA

Add `https://github.com/r0bb10/HA-GOWA` under **Settings → Apps → App Store → Repositories**. Install **GOWA** once its image is published.

1. In the App's **Configuration** tab, set a password of at least 16 ASCII characters without whitespace or commas. Start the App.
2. Open **Open Web UI** or enable **Show in sidebar**. Create a device and pair it from WhatsApp's **Linked devices** screen.
3. In HA-GOWA, use `http://<app-hostname>:3000`, username `gowa`, and the password from step 1. Use the hostname shown on the App's **Info** tab.

The sidebar uses your Home Assistant session. The API listens on the internal App network and requires Basic Auth. Neither port is published to the LAN.

The dashboard ships with the App image, so it does not need to download the UI on first start.

The App keeps session data in `/data`. Supervisor briefly stops GOWA for backups so SQLite can be copied while it is idle. To roll back, restore a pre-update backup of the GOWA App; keep the corresponding image tag available in the registry.

For the first release, run **Follow GOWA releases** from the default branch and make the `ha-gowa` package public in GitHub Packages. Supervisor needs to be able to pull it without registry credentials.
