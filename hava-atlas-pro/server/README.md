# Hava Atlas Live v1
This is a deployable independent data service, not a currently provisioned host. It retains the exact existing regional JSON schema and runs separate GFS and ECMWF 0.25 workers. GFS uses NOAA AWS and NOMADS; ECMWF uses the existing official source. Workers sleep 45 seconds after each batch; actual refresh is limited by retrieval and decoding time. No guaranteed source release minute. The app keeps GitHub as fallback. Other models and worldwide frame files remain on the existing infrastructure.

## Deployment
Use an always-on Linux host with Docker and Compose, adequate CPU/RAM, storage and bandwidth. Point a domain DNS record at the host and allow ports 80 and 443. From the repository:
```sh
cd hava-atlas-pro/server
ATLAS_DOMAIN=weather.example.com docker compose up -d --build
docker compose logs -f worker
```
Check https://weather.example.com/health.json and /raw/gfs-long-meta.json before setting the HTTPS address using the APK's Veri button. HTTPS certificates are obtained by Caddy. No GitHub token needed. This example domain is a placeholder, not a live endpoint. Test source access and monitor memory/storage before production.