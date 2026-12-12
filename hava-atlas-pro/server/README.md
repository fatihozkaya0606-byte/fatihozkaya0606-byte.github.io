# Hava Atlas Live v1
Deployable independent data service. No live host is provisioned by this repository. Separate persistent workers produce GFS, ECMWF 0.25-degree early data, ECMWF 0.1-degree Turkey HD and ECMWF Europe regional data using the existing validated official model builders. Completed run archives remain on the data volume. Workers retry after each batch; the real upstream publication time is not guaranteed. The app compares verified metadata and uses the independent source for matching forecast frames and archives with GitHub fallback. ICON, AI and worldwide products retain the existing infrastructure.

## Deployment
Use an always-on Linux host with Docker and Compose, adequate CPU/RAM, storage and bandwidth. Set DNS for your actual hostname and allow ports 80 and 443.
```sh
cd hava-atlas-pro/server
ATLAS_DOMAIN=weather.example.com docker compose up -d --build
docker compose logs -f worker
```
The domain above is an example only. Check HTTPS /health.json and the following /raw/ endpoints:
- gfs-long-meta.json
- ecmwf-early-long-meta.json
- ecmwf-hd-long-meta.json
- ecmwf-europe-long-meta.json

Verify a current run, matching forecast steps and actual frame downloads before entering the HTTPS origin in the app's Veri menu. Caddy provides TLS. The worker health document identifies recent batch checks, but a successful batch alone does not prove that a new forecast was published. Monitor storage use; archives are not automatically deleted. No GitHub token is needed. Upstream data is openly licensed; hosting itself may incur charges. Source attribution remains unchanged.
