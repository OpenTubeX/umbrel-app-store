# OpenTubeX app store for umbrelOS

This [community app store](https://github.com/getumbrel/umbrel-community-app-store) installs the [OpenTubeX](https://opentubex.org) web app on umbrelOS, together with its own Invidious server.

## Add the store

1. In umbrelOS, open the App Store.
2. Open the menu in the top right corner and select **Community App Stores**.
3. Paste `https://github.com/OpenTubeX/umbrel-app-store` and select **Add**.
4. Open the OpenTubeX app store and install OpenTubeX.

The app needs umbrelOS 2.0 or later.

## HTTPS

Browsers only let OpenTubeX save your library on secure connections, so umbrelOS opens it over HTTPS. Use Tailscale Serve, umbrelOS's Local HTTPS (install and trust Umbrel's certificate on each device, as described under **Settings → Advanced settings**), or another HTTPS reverse proxy.

## What the app runs

| Service | Image |
| --- | --- |
| OpenTubeX web app (Caddy) | [`ghcr.io/opentubex/opentubex-web`](https://github.com/OpenTubeX/OpenTubeX/pkgs/container/opentubex-web) |
| Invidious | [`ceramicwhite/invidious`](https://hub.docker.com/r/ceramicwhite/invidious), a multi-arch build that Umbrel's Invidious app also uses |
| Invidious companion | [`quay.io/invidious/invidious-companion`](https://quay.io/repository/invidious/invidious-companion) |
| PostgreSQL | [`postgres`](https://hub.docker.com/_/postgres) |

umbrelOS derives the Invidious keys and the database password from the install's app seed. The Invidious database and the companion cache are stored in the app's data folder.

## Support

Report problems with OpenTubeX or this package in the [OpenTubeX issue tracker](https://github.com/OpenTubeX/OpenTubeX/issues).
