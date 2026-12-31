# Free Deployment Guide (₹0) · Hugging Face Spaces + Telegram + WhatsApp Sandbox

All three channels run from this single repository on one free Hugging Face Docker Space (2 vCPU, 16 GB RAM, ₹0, no credit card). Never commit tokens or secrets to Git — configure them only as Hugging Face Space Secrets.

---

## 1. Deploy the Web Simulator on Hugging Face Spaces (~5 min)

1. Open [huggingface.co/new-space](https://huggingface.co/new-space).
2. Set:
   - **Space name:** `hackniche-relay`
   - **SDK:** `Docker` -> **Blank**
   - **Hardware:** `CPU basic · free`
   - **Visibility:** `Public`
3. Connect or push this GitHub repo (`https://github.com/Yug-Shah17/hackniche-bot`) to your Space.
4. Wait ~5 minutes for the Docker build (`model_files.py` downloads and SHA256-verifies the pinned `all-MiniLM-L6-v2` ONNX model automatically).
5. Open `https://<your-hf-username>-hackniche-relay.hf.space`:
   - **Mobile view (phones):** Participant chatbot.
   - **Desktop view (laptop):** Organizer inbox (Open / Priority / Filtered / Claim / Reply).

---

## 2. Enable Live Telegram Bot + Real Organizer Group (~3 min, never expires)

1. Message `@BotFather` on Telegram -> `/newbot` -> copy the bot token.
2. Create a Telegram Group (e.g., `HackNiche Organizers`), add your new bot to the group, and grant it permission to read messages (or disable Group Privacy in `@BotFather` -> `/mybots` -> Bot Settings -> Group Privacy -> Turn off).
3. Send one message in the group, then visit `https://api.telegram.org/bot<YOUR_TOKEN>/getUpdates` in your browser and copy the group `"chat":{"id": -100...}` number.
4. In your Hugging Face Space -> **Settings -> Variables and secrets -> New secret**, add:
   - `TELEGRAM_BOT_TOKEN` = `<your BotFather token>`
   - `TELEGRAM_GROUP_ID` = `<negative group chat id, e.g. -1001234567890>`
5. The Space restarts automatically. Now:
   - Anyone can DM your Telegram bot for instant verified 4.0 answers.
   - Unsupported or safety questions post `Q1 · ...` into your real Telegram Organizer Group.
   - Any organizer can swipe-reply (or type `Q1 <answer>`) to send one attributed reply back to the participant DM and block duplicates.

---

## 3. Enable Meta WhatsApp 5-Number Developer Sandbox (~10 min today; 30 s refresh on interview morning)

1. Go to [developers.facebook.com](https://developers.facebook.com/) -> **Create App** -> **Other** -> **Business** -> add **WhatsApp**.
2. In **WhatsApp -> API Setup**:
   - Copy the **Phone number ID** (`WA_PHONE_ID`) and the temporary **Access Token** (`WA_ACCESS_TOKEN`).
   - Under **To**, add your own phone number (and up to 4 other test numbers) and verify each with the 1-time WhatsApp OTP.
3. In **App Settings -> Basic**, copy the **App Secret** (`WA_APP_SECRET`).
4. In your Hugging Face Space -> **Settings -> Variables and secrets**, add these **Secrets**:
   - `WA_RECEIVE` = `1`
   - `WA_SEND` = `1`
   - `WA_VERIFY_TOKEN` = `<any random secret string you choose>`
   - `WA_PHONE_ID` = `<Phone number ID from API Setup>`
   - `WA_APP_SECRET` = `<App Secret from Basic Settings>`
   - `WA_ACCESS_TOKEN` = `<Temporary Access Token from API Setup>`
5. In Meta Dashboard -> **WhatsApp -> Configuration -> Webhook**:
   - **Callback URL:** `https://<your-hf-username>-hackniche-relay.hf.space/webhook`
   - **Verify token:** same value as `WA_VERIFY_TOKEN`
   - Click **Verify and save**, then subscribe to **`messages`**.
6. **On interview morning (30 seconds):** Open Meta **API Setup** -> click **Generate** for a fresh 24-hour token -> update `WA_ACCESS_TOKEN` in Hugging Face Space Secrets.
7. Send a WhatsApp message from your whitelisted phone to Meta's test number:
   - FAQs reply directly on WhatsApp.
   - Unsupported or safety messages appear in your Organizer Web Inbox tagged **`WhatsApp`** — click **Claim** and **Reply** to send the organizer answer back to WhatsApp.
