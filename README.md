# 🤖 Kumbaya LP Bot — WETH/USDm TX Farmer

Bot otomatis untuk farming LP di Kumbaya DEX (MegaETH).

**Fitur:**
- Auto wrap ETH → WETH → swap ke USDm
- Add LP otomatis di pool WETH/USDm range ±3%
- Auto rebalancing kalau harga out of range
- Jalan 24/7 tanpa intervensi manual

---

## Cara pakai

### 1. Clone repo & setup config
```bash
git clone https://github.com/YOUR_USERNAME/kumbaya-lp-bot
cd kumbaya-lp-bot

# Copy template config
cp config.example.py config.py
```

Edit `config.py`, isi private key kamu:
```python
PRIVATE_KEY = "private_key_kamu_disini"
```

### 2. Install dependencies
```bash
pip3 install web3
```

### 3. Jalanin
```bash
python3 bot.py
```

---

## 🖥️ Setup di Mac Mini (24/7)

### Install Python
Download di https://python.org — pilih versi 3.11+

### Install dependencies
```bash
pip3 install web3
```

### Biar jalan otomatis (pakai launchd)
```bash
nano ~/Library/LaunchAgents/com.kumbaya.bot.plist
```

Isi (ganti `USERNAME` dengan username Mac kamu):
```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.kumbaya.bot</string>
    <key>ProgramArguments</key>
    <array>
        <string>/usr/bin/python3</string>
        <string>/Users/USERNAME/kumbaya-lp-bot/bot.py</string>
    </array>
    <key>WorkingDirectory</key>
    <string>/Users/USERNAME/kumbaya-lp-bot</string>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <true/>
    <key>StandardOutPath</key>
    <string>/Users/USERNAME/kumbaya-lp-bot/kumbaya_bot.log</string>
    <key>StandardErrorPath</key>
    <string>/Users/USERNAME/kumbaya-lp-bot/kumbaya_bot_error.log</string>
</dict>
</plist>
```

```bash
# Aktifkan
launchctl load ~/Library/LaunchAgents/com.kumbaya.bot.plist

# Stop
launchctl unload ~/Library/LaunchAgents/com.kumbaya.bot.plist
```

### Biar Mac Mini gak sleep
System Settings → Battery → set "Turn display off" ke **Never**
Atau install app **Amphetamine** (gratis di App Store)

---

## 🖧 Setup di VPS (Ubuntu/Debian)

Rekomendasi spek: **1 vCPU, 512MB RAM** — cukup banget, bot ini ringan.
Provider murah: Contabo, Hetzner, DigitalOcean, Vultr.

### 1. Login ke VPS
```bash
ssh root@IP_VPS_KAMU
```

### 2. Install Python & dependencies
```bash
apt update && apt install -y python3 python3-pip git

pip3 install web3
```

### 3. Clone repo & setup config
```bash
git clone https://github.com/YOUR_USERNAME/kumbaya-lp-bot
cd kumbaya-lp-bot

cp config.example.py config.py
nano config.py  # isi private key
```

### 4. Test dulu
```bash
python3 bot.py
```
Kalau muncul `Bot running`, berarti sukses. Stop dulu dengan `Ctrl+C`.

### 5. Jalanin 24/7 pakai PM2 (recommended)
```bash
# Install PM2
npm install -g pm2

# Jalanin bot
pm2 start bot.py --interpreter python3 --name kumbaya-bot

# Auto restart kalau VPS reboot
pm2 startup
pm2 save
```

Command PM2 yang berguna:
```bash
pm2 status              # cek status bot
pm2 logs kumbaya-bot    # lihat log live
pm2 stop kumbaya-bot    # stop bot
pm2 restart kumbaya-bot # restart bot
```

### Alternatif: pakai screen
```bash
screen -S kumbaya

python3 bot.py

# Detach: Ctrl+A lalu D
# Balik lagi: screen -r kumbaya
```

### Cek log
```bash
tail -f ~/kumbaya-lp-bot/kumbaya_bot.log
```

---

## ⚠️ Keamanan

1. **Jangan pernah push `config.py` ke GitHub** — sudah di-block via `.gitignore`
2. Pakek wallet khusus farming, jangan wallet utama
3. Pastikan selalu ada ETH buat gas
4. Kalau pakai VPS, jangan kasih akses root ke orang lain

---

## Struktur file

```
kumbaya-lp-bot/
├── bot.py              ← script utama
├── config.py           ← config kamu (JANGAN di-push, sudah di .gitignore)
├── config.example.py   ← template config
├── .gitignore
└── README.md
```
