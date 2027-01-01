# Sharing the app with other people

Other people install the APK and sign in through a temporary public **https link** to your
laptop's backend. The link is created by a free Cloudflare Quick Tunnel (no account needed).

```
Friend's phone  ──https──>  xyz.trycloudflare.com  ──tunnel──>  your laptop 127.0.0.1:8000
```

## Which connection to use

| Connection | Speed | Works from | Link | Start with |
|---|---|---|---|---|
| USB cable | Instant | Next to the laptop | `http://127.0.0.1:8000` | `start-backend.ps1` + `connect-phone.ps1` |
| Same Wi-Fi / phone hotspot | Instant (direct) | Same network only | `http://<laptop IP>:8000` | `start-backend-lan.ps1` (instead of `start-backend.ps1`) |
| ngrok (recommended public link) | Fast | Anywhere | Fixed `https://….ngrok-free…` | `start-backend.ps1` + `start-tunnel-ngrok.ps1` |
| Cloudflare quick tunnel | Fast when it connects | Anywhere | Changes each time | `start-backend.ps1` + `start-tunnel.ps1` |
| localhost.run | Often slow (free tier throttled) | Anywhere | Changes every few hours | `start-backend.ps1` + `start-tunnel-ssh.ps1` |

**Why a public link can be slow:** the request goes phone → tunnel company's servers → your laptop
and back. The backend itself answers in about 5 ms; any extra delay is added by the tunnel service.
localhost.run deliberately slows busy free tunnels (its banner shows "delayed …"), which can exceed
the app's 30-second wait. No code change can remove a delay inside another company's servers, so use
Same Wi-Fi mode or ngrok when speed matters.

**ngrok one-time setup:** `winget install --id Ngrok.Ngrok`, sign up free at
https://dashboard.ngrok.com, copy your authtoken, then run `ngrok config add-authtoken YOUR_TOKEN`
in a new terminal. Free plan: one fixed address, 20,000 requests and 1 GB per month
([ngrok free plan limits](https://ngrok.com/docs/pricing-limits/free-plan-limits)).

## One-time preparation

1. **Build the APK** in Android Studio: **Build → Build App Bundle(s) / APK(s) → Build APK(s)** →
   click **locate**. The file is `android-app\app\build\outputs\apk\debug\app-debug.apk`.
2. **Create a view-only account** for each person (they can look, not change anything):
   ```powershell
   .\scripts\create-user.ps1 friend -Viewer
   ```

## Each time you share

1. Terminal 1: `.\scripts\start-backend.ps1`
2. Terminal 2 (optional, for live data): `.\scripts\start-agent.ps1`
3. Terminal 3: `.\scripts\start-tunnel.ps1`. The first time, it offers to download `cloudflared`
   (~50 MB) into the `tools` folder. Wait for a line like `https://word-word-word.trycloudflare.com`.
4. Send the person:
   - the **APK** file (WhatsApp, Google Drive or USB),
   - the **link** from step 3,
   - their **username and password**.
5. They install the APK (allow **Install unknown apps**; a Play Protect warning is normal for apps
   outside the Play Store), open SentinelMesh, paste the link into **Backend address**, and sign in.

Your own phone can use the same link instead of the USB cable, from any network.

## Stop sharing

- Press **Ctrl+C** in the tunnel window. The link stops working immediately for everyone.
- Remove one person's access: `.\scripts\manage-users.ps1 disable friend` (their sign-in stops
  working at once; `enable` turns it back on). List accounts: `.\scripts\manage-users.ps1 list`.

## Limits and risks

| Topic | What to know |
|---|---|
| Availability | Works only while your laptop, the backend and the tunnel are running |
| Link | Random and temporary: it changes every time you start the tunnel |
| Exposure | Anyone with the link can reach the sign-in page. Accounts, Argon2 passwords, expiring tokens and rate limits protect it; still, use demo data only and strong passwords |
| Roles | View-only accounts cannot change incidents, enroll or revoke devices (the backend returns 403) |
| Encryption | Traffic between phones and Cloudflare is HTTPS; the tunnel connects to the backend on your own laptop |
| Service | Cloudflare Quick Tunnels are free but have no uptime guarantee and a limit of about 200 simultaneous requests: fine for a demo, not for production |
| Permanent link | Requires hosting the backend on a server (future work) |

Source: [Cloudflare Quick Tunnels documentation](https://developers.cloudflare.com/argo-tunnel/trycloudflare).

## Troubleshooting

| Problem | Fix |
|---|---|
| `The backend is not running` | Start `.\scripts\start-backend.ps1` first |
| Download fails | Install with `winget install --id Cloudflare.cloudflared`, then run the script again |
| Cloudflare times out (`Client.Timeout exceeded`) | Retry in a minute, or use the backup: `.\scripts\start-tunnel-ssh.ps1` (localhost.run via the SSH built into Windows; nothing to install) |
| No trycloudflare link appears | Check your internet. If you have a `.cloudflared\config.yaml` in your user folder, rename it temporarily (Quick Tunnels don't run with one) |
| App says "Cannot reach the backend" | Check the link has no spaces or extra path, that the tunnel window is still open, and that it starts with `https://` |
| "View-only accounts…" message | Expected for viewer accounts; sign in as the administrator to change incidents |
