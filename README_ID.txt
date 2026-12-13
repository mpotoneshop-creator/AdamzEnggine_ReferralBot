ADAMZENGGINE REFERRAL BOT — TERMUX

PENTING:
- Token yang pernah dikirim ke chat harus di-REVOKE lewat @BotFather.
- Jangan bagikan token baru. Masukkan hanya di file .env lokal Termux.
- Jadikan bot sebagai ADMIN channel agar pemeriksaan keanggotaan berjalan.
- Isi BOT_USERNAME dan REQUIRED_CHANNEL pada .env.

INSTALASI:
1. pkg update -y && pkg upgrade -y
2. pkg install python nano unzip -y
3. Ekstrak ZIP ini ke folder pilihan.
4. cd AdamzEnggine_ReferralBot
5. python -m venv .venv
6. source .venv/bin/activate
7. pip install -r requirements.txt
8. cp .env.example .env
9. nano .env
10. Ekspor variabel:
    set -a; source .env; set +a
11. Jalankan:
    python bot.py

CATATAN REFERRAL:
- Link referral dibuat unik per user.
- Satu akun Telegram hanya terdaftar sekali.
- Tidak menghitung undangan ke diri sendiri.
- 2 undangan valid = 1 reward.
- Referral bot menyimpan data pada referrals.sqlite3.

BATAS INTEGRASI PANEL:
File APK yang diperiksa hanya menunjukkan:
https://api.vxs.web.id/evadam.php
dipakai untuk validasi/login key (POST, pemeriksaan key, durasi, batas perangkat).
Tidak ditemukan kontrak API untuk membuat key baru. Karena itu tombol CLAIM belum
mengirim request ke endpoint tersebut dan tidak mengarang endpoint/parameter.
Agar key benar-benar terbit otomatis, diperlukan endpoint create/generate key yang
resmi atau dokumentasi/source backend yang menyediakan fungsi tersebut.

AKSES ADMIN/TESTER PRIBADI:
1. Jalankan bot, buka chat bot dan kirim /myid.
2. Salin angka Telegram ID yang diberikan bot.
3. Stop bot (CTRL+C), edit .env:
   ADMIN_IDS=123456789
4. Simpan, lalu jalankan ulang bot.
Akun pada ADMIN_IDS bisa membuka menu tanpa wajib join dan tanpa referral,
tidak dihitung sebagai referral orang lain. Tombol claim hanya menampilkan
status tes; belum menerbitkan key karena endpoint generate panel belum diketahui.
Jangan masukkan token bot ke chat atau screenshot.
