"""
browser_launcher.py
===================
Peluncur browser bersama untuk semua profil automasi (login & upload).

MASALAH YANG DIPECAHKAN:
Meta/Facebook (dan TikTok) memblokir halaman login ketika browser dibuka
menggunakan Chromium *bawaan* Playwright — jendela browser terbuka tapi
halaman Facebook hanya putih/tidak pernah termuat, walaupun alamat login
diketik manual.

SOLUSI:
1. Utamakan membuka **Google Chrome asli** yang terpasang di Windows
   (channel="chrome"). Chrome asli punya sidik jari (fingerprint) browser
   normal sehingga Meta/TikTok/Google tidak memblokirnya.
2. Jika Chrome tidak terpasang, baru fallback ke Chromium bawaan Playwright.
3. Suntikkan script anti-deteksi agar tanda "webdriver" disembunyikan.
"""
import asyncio
import os
import time
import socket
import subprocess


# ---------------------------------------------------------------------------
# DNS helpers & Profile Cleanup
# ---------------------------------------------------------------------------
def _kill_profile_chrome(user_data_dir):
    """Membunuh proses Chrome zombie yang mengunci user_data_dir tertentu."""
    try:
        norm_dir = os.path.basename(user_data_dir)
        ps_script = (
            f"Get-CimInstance Win32_Process -Filter \"Name='chrome.exe'\" | "
            f"Where-Object {{ $_.CommandLine -like '*{norm_dir}*' }} | "
            f"ForEach-Object {{ Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }}"
        )
        subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_script],
                       capture_output=True, timeout=15)
        time.sleep(1)
    except Exception:
        pass
_CHROME_POLICY_KEY = r"HKCU\Software\Policies\Google\Chrome"
_DOH_TEMPLATES = "https://dns.google/dns-query https://cloudflare-dns.com/dns-query"
# True jika program ini sendiri yang mengaktifkan kebijakan (agar tidak menghapus
# kebijakan DoH milik pengguna yang sudah ada sebelumnya).
_doh_set_by_us = False


def host_resolves(host):
    """Cek apakah hostname bisa di-resolve oleh DNS sistem mesin ini."""
    try:
        socket.getaddrinfo(host, None)
        return True
    except Exception:
        return False


def _policy_value_exists(name):
    try:
        r = subprocess.run(
            ["reg", "query", _CHROME_POLICY_KEY, "/v", name],
            capture_output=True, text=True, timeout=15,
        )
        return r.returncode == 0
    except Exception:
        return False


def _policy_matches_ours():
    """True bila kebijakan DoH yang terpasang persis milik program ini
    (mode secure + template yang sama). Dipakai untuk "mengklaim" kebijakan
    sisa crash agar bisa dibersihkan, tanpa mengganggu kebijakan pengguna."""
    try:
        r1 = subprocess.run(
            ["reg", "query", _CHROME_POLICY_KEY, "/v", "DnsOverHttpsMode"],
            capture_output=True, text=True, timeout=15,
        )
        r2 = subprocess.run(
            ["reg", "query", _CHROME_POLICY_KEY, "/v", "DnsOverHttpsTemplates"],
            capture_output=True, text=True, timeout=15,
        )
        return "secure" in r1.stdout and _DOH_TEMPLATES in r2.stdout
    except Exception:
        return False


def enable_doh_policy():
    """
    Aktifkan Secure DNS (DNS-over-HTTPS) untuk Chrome via kebijakan HKCU.

    PENTING: Sebagian jaringan/ISP/DNS lokal GAGAL me-resolve www.facebook.com,
    sehingga halaman login FB tidak pernah terbuka (error DNS) walau alamatnya
    diketik manual. Dengan Secure DNS, Chrome me-resolve www.facebook.com lewat
    Google/Cloudflare (HTTPS) sehingga halaman login bisa dimuat.

    - Tanpa hak admin (HKCU).
    - Jika pengguna sudah punya kebijakan DoH sendiri, dihormati (tidak ditimpa).
    Mengembalikan True jika kebijakan dipasang oleh program ini.
    """
    global _doh_set_by_us
    if _policy_value_exists("DnsOverHttpsMode"):
        if _policy_matches_ours():
            # Sisa crash dari program ini sendiri — klaim agar bisa dibersihkan
            _doh_set_by_us = True
            return True
        return False  # kebijakan pengguna berbeda — jangan diubah
    try:
        subprocess.run(
            ["reg", "add", _CHROME_POLICY_KEY, "/v", "DnsOverHttpsMode",
             "/t", "REG_SZ", "/d", "secure", "/f"],
            capture_output=True, timeout=15,
        )
        subprocess.run(
            ["reg", "add", _CHROME_POLICY_KEY, "/v", "DnsOverHttpsTemplates",
             "/t", "REG_SZ", "/d", _DOH_TEMPLATES, "/f"],
            capture_output=True, timeout=15,
        )
        _doh_set_by_us = True
        return True
    except Exception:
        return False


def disable_doh_policy():
    """
    Hapus HANYA kebijakan DoH yang dipasang oleh program ini (tidak menyentuh
    kebijakan lain milik pengguna). Aman dipanggil kapan saja.
    """
    global _doh_set_by_us
    if not _doh_set_by_us:
        return
    for name in ("DnsOverHttpsMode", "DnsOverHttpsTemplates"):
        try:
            subprocess.run(
                ["reg", "delete", _CHROME_POLICY_KEY, "/v", name, "/f"],
                capture_output=True, timeout=15,
            )
        except Exception:
            pass
    _doh_set_by_us = False


# ---------------------------------------------------------------------------
# Script anti-deteksi: menyamarkan tanda browser otomatis
# ---------------------------------------------------------------------------
ANTI_DETECTION_INIT_SCRIPT = """
() => {
    try {
        // 1. Sembunyikan tanda WebDriver (deteksi utama Meta/FB & TikTok)
        Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
    } catch (e) {}

    try {
        // 2. window.chrome — browser asli selalu punya objek ini
        if (!window.chrome) {
            window.chrome = { runtime: {} };
        }
    } catch (e) {}

    try {
        // 3. Bahasa & permission agar terlihat seperti browser normal
        Object.defineProperty(navigator, 'languages', { get: () => ['id-ID', 'id', 'en-US', 'en'] });

        const origQuery = window.navigator.permissions && window.navigator.permissions.query;
        if (origQuery) {
            window.navigator.permissions.query = (parameters) =>
                parameters && parameters.name === 'notifications'
                    ? Promise.resolve({ state: Notification.permission })
                    : origQuery(parameters);
        }
    } catch (e) {}

}
"""


async def launch_profile_browser(playwright, user_data_dir, timeout=90000):
    """
    Membuka browser dengan profil persisten (user_data_dir).

    Prioritas:
      1. Google Chrome asli  (channel="chrome")  <- yang paling jarang diblokir Meta/TikTok
      2. Chromium bawaan Playwright              <- fallback bila Chrome tidak terpasang

    Mengembalikan tuple: (context, page, browser_label)
    Jika keduanya gagal, mengangkat RuntimeError.
    """
    common_args = [
        "--disable-blink-features=AutomationControlled",
        "--no-first-run",
        "--no-default-browser-check",
        "--lang=id-ID",
        "--start-maximized",
    ]
    common_opts = dict(
        user_data_dir=user_data_dir,
        headless=False,
        args=common_args,
        ignore_default_args=["--enable-automation"],  # hilangkan "Chrome sedang dikendalikan software otomatis"
        no_viewport=True,                             # browser mengikuti ukuran layar
        timeout=timeout,                              # waktu tunggu launch lebih lega
    )

    # Aktifkan Secure DNS (DNS-over-HTTPS) untuk Chrome — memperbaiki DNS
    # www.facebook.com yang gagal di-resolve oleh DNS sistem (penyebab utama
    # halaman login FB tidak pernah terbuka).
    if enable_doh_policy():
        print("[*] Secure DNS (DNS-over-HTTPS) diaktifkan untuk Chrome.")
    elif not _policy_value_exists("DnsOverHttpsMode"):
        print("[!] Gagal mengaktifkan Secure DNS otomatis — jika halaman login blank,")
        print("    aktifkan manual di chrome://settings/security (Use secure DNS).")

    # Bersihkan proses Chrome zombie yang mungkin mengunci profil ini sebelum launch
    _kill_profile_chrome(user_data_dir)

    browser_label = None
    context = None

    # Coba launch dengan retry (2 percobaan untuk mengatasi lock transien)
    max_retries = 2
    for attempt in range(1, max_retries + 1):
        try:
            # 1) Coba Google Chrome asli
            context = await playwright.chromium.launch_persistent_context(
                channel="chrome", **common_opts
            )
            browser_label = "Google Chrome (asli)"
            print("[+] Browser terbuka: Google Chrome (asli)")
            break
        except Exception as e1:
            print(f"[!] Chrome asli gagal (percobaan {attempt}/{max_retries}): {e1}")
            if attempt == max_retries:
                # 2) Fallback terakhir: Chromium bawaan Playwright
                try:
                    opts_fallback = dict(common_opts)
                    context = await playwright.chromium.launch_persistent_context(**opts_fallback)
                    browser_label = "Chromium bawaan Playwright"
                    print("[+] Browser terbuka: Chromium bawaan Playwright")
                    break
                except Exception as e2:
                    print(f"[-] Chromium juga gagal: {e2}")
                    raise RuntimeError(
                        "Gagal membuka browser (baik Google Chrome maupun Chromium).\n"
                        f"Pastikan Google Chrome terinstal. Error: {e2}"
                    ) from e2
            else:
                print("[!] Menunggu 2 detik sebelum mencoba ulang...")
                time.sleep(2)

    # Sembunyikan tanda automasi di setiap halaman yang dibuka.
    # Jika gagal, tutup context agar tidak ada proses browser yang bocor.
    try:
        await context.add_init_script(ANTI_DETECTION_INIT_SCRIPT)
    except Exception:
        try:
            await context.close()
        except Exception:
            pass
        raise RuntimeError("Gagal menyuntikkan skrip anti-deteksi ke browser.")

    # Ambil halaman pertama (menghindari tab ganda)
    page = context.pages[0] if context.pages else await context.new_page()

    return context, page, browser_label


async def page_has_content(page, min_chars=150):
    """
    Deteksi halaman kosong (blank). Meta/TikTok kadang menampilkan halaman
    putih tanpa isi ketika mendeteksi browser otomatis.

    CATATAN: halaman yang diblokir Meta sering tetap punya judul (title)
    seperti "Facebook" tapi isinya kosong. Karena itu penilaian hanya
    berdasarkan teks isi (body), BUKAN judul, agar fallback tetap jalan.
    """
    try:
        body_len = await page.evaluate(
            """() => {
                return document.body ? document.body.innerText.trim().length : 0;
            }"""
        )
        return body_len >= min_chars
    except Exception:
        return False


async def navigate_with_fallback(page, urls, wait_after=6):
    """
    Mencoba membuka daftar URL satu per satu sampai ada halaman yang benar-benar
    termuat (tidak blank). Mengembalikan URL yang berhasil dibuka, atau None.

    - wait_until='domcontentloaded' (bukan 'load') karena halaman Meta sangat
      berat dan jarang memicu event 'load'.
    - Jika halaman masih kosong setelah wait_after detik, coba URL berikutnya.
    """
    total = len(urls)
    for i, url in enumerate(urls, 1):
        try:
            print(f"    [{i}/{total}] Membuka: {url}")
            await page.goto(url, wait_until="domcontentloaded", timeout=60000)
            await asyncio.sleep(wait_after)

            if await page_has_content(page):
                print(f"    [OK] Halaman termuat: {page.url}")
                return page.url

            print("    [!] Halaman masih kosong (blank). Mencoba alamat cadangan...")
        except Exception as e:
            print(f"    [!] Gagal membuka halaman: {e}")

    return None
