import asyncio
from playwright.async_api import async_playwright
from browser_launcher import launch_profile_browser
import sys
import os
import logging
from datetime import datetime
import time
import random
from resilient_ai import chat_with_fallback

# Aktifkan anti-sleep agar upload tidak terganggu saat laptop terkunci
try:
    import keep_awake
    keep_awake.enable()
except ImportError:
    pass

# Console Windows default cp1252 tidak bisa menampilkan emoji -> UnicodeEncodeError
# saat dijalankan manual dari CLI. Paksa UTF-8 agar log aman.
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    except Exception:
        pass

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROFILES_DIR = os.path.join(BASE_DIR, "browser_profiles")
LOG_FILE = os.path.join(BASE_DIR, "automation_run.log")

# Konfigurasi Logging (pakai handler eksplisit agar tidak ada ResourceWarning)
if not logging.root.handlers:
    _log_fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
    _stream_h = logging.StreamHandler(sys.stdout)
    _stream_h.setFormatter(_log_fmt)
    _file_h = logging.FileHandler(LOG_FILE, mode="a", encoding="utf-8")
    _file_h.setFormatter(_log_fmt)
    logging.root.setLevel(logging.INFO)
    logging.root.addHandler(_stream_h)
    logging.root.addHandler(_file_h)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Konstanta & helper Meta Business Suite (Reels Composer)
# ---------------------------------------------------------------------------
META_COMPOSER_URL = "https://business.facebook.com/latest/reels_composer"
META_HOME_URL = "https://business.facebook.com/latest/home"
DEBUG_DIR = os.path.join(BASE_DIR, "debug_meta")

CAPTION_KEYWORDS = ("caption", "tulis", "teks", "deskripsi", "description", "write", "share")


def _meta_ts():
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def _get_ai_enhanced_caption(title, description):
    """Gunakan AI untuk membuat caption yang lebih menarik (judul + hashtag viral)."""
    try:
        prompt = (
            f"Buatkan caption Instagram/Facebook Reels yang viral dan menarik berdasarkan:\n"
            f"Judul: {title}\n"
            f"Deskripsi: {description}\n\n"
            f"Ketentuan:\n"
            f"1. Gunakan gaya bahasa yang mengundang rasa penasaran (hook).\n"
            f"2. Tambahkan 3-5 hashtag relevan yang sedang tren.\n"
            f"3. Gunakan emoji yang sesuai.\n"
            f"4. Jangan gunakan kata-kata terlalu kaku.\n"
            f"5. Berikan hasil akhir caption saja tanpa komentar tambahan."
        )
        enhanced = chat_with_fallback(prompt)
        if enhanced:
            logger.info("Meta: Caption ditingkatkan menggunakan AI.")
            return enhanced
    except Exception as e:
        logger.warning(f"Meta: Gagal meningkatkan caption via AI ({e}), menggunakan original.")
    return f"{title}\n\n{description}"

async def _page_dump(page, tag):
    """Simpan screenshot + teks halaman untuk diagnosa (folder debug_meta/)."""
    try:
        os.makedirs(DEBUG_DIR, exist_ok=True)
    except Exception:
        pass
    ts = _meta_ts()
    shot = os.path.join(DEBUG_DIR, f"shot_{tag}_{ts}.png")
    txt = os.path.join(DEBUG_DIR, f"page_{tag}_{ts}.txt")
    try:
        await page.screenshot(path=shot, full_page=False)
        logger.info(f"[DEBUG] Screenshot disimpan: {shot}")
    except Exception as e:
        logger.warning(f"[DEBUG] Gagal screenshot: {e}")
    try:
        data = await page.evaluate(
            "() => ({ url: location.href, title: document.title,"
            " body: (document.body ? document.body.innerText : '').slice(0, 5000) })"
        )
        with open(txt, "w", encoding="utf-8") as f:
            f.write(f"URL: {data['url']}\nTITLE: {data['title']}\n\n--- BODY ---\n{data['body']}")
        logger.info(f"[DEBUG] Dump teks halaman disimpan: {txt}")
    except Exception as e:
        logger.warning(f"[DEBUG] Gagal dump teks: {e}")
    return shot, txt


def _looks_like_login(page):
    try:
        url = page.url.lower()
        if any(s in url for s in ("login", "checkpoint", "unsupportedbrowser", "blocked")):
            return True
    except Exception:
        pass
    return False


async def _click_exact_text(page, texts, exact=True, scope_dialog=False, prefer_last=False):
    """Klik elemen visible dengan teks cocok. prefer_last=True -> klik yang PALING BAWAH
    (dipakai saat panel konfirmasi terbuka: tombol 'Bagikan' bawah harus diklik,
    bukan 'Bagikan' di bar atas). Kembalikan teks yang diklik / None."""
    for t in texts:
        try:
            loc = page.get_by_text(t, exact=exact)
            n = await loc.count()
            idx_range = range(n - 1, -1, -1) if prefer_last else range(n)
            for i in idx_range:
                el = loc.nth(i)
                try:
                    if not await el.is_visible():
                        continue
                    if scope_dialog:
                        in_dialog = await el.evaluate(
                            """(e) => {
                                let p = e.parentElement;
                                while (p) {
                                    if (p.getAttribute && p.getAttribute('role') === 'dialog') return true;
                                    p = p.parentElement;
                                }
                                return false;
                            }"""
                        )
                        if not in_dialog:
                            continue
                    await el.scroll_into_view_if_needed()
                    await el.click(timeout=3000)
                    return t
                except Exception:
                    continue
        except Exception:
            continue
    return None


async def _has_visible_text(page, texts):
    """Cek apakah ada elemen visible dengan teks cocok (tanpa mengklik)."""
    for t in texts:
        try:
            loc = page.get_by_text(t, exact=True)
            n = await loc.count()
            for i in range(n):
                try:
                    if await loc.nth(i).is_visible():
                        return t
                except Exception:
                    continue
        except Exception:
            continue
    return None


async def _dismiss_blocking_dialogs(page):
    """Tutup dialog penghalang: account chooser, banner cookie/consent, 'Got it'."""
    try:
        loc = page.locator("[role='dialog']")
        n = await loc.count()
        for i in range(n):
            dlg = loc.nth(i)
            try:
                if not await dlg.is_visible():
                    continue
                txt = (await dlg.inner_text() or "").lower()
                if any(k in txt for k in ("choose an account", "pilih akun", "continue as",
                                          "lanjutkan sebagai", "who are you")):
                    row = dlg.locator("[role='button'], [role='option'], li").first
                    await row.click(timeout=3000)
                    logger.info("Meta: Account chooser dijawab (pilih akun pertama).")
                    await asyncio.sleep(3)
                    return
            except Exception:
                continue
    except Exception:
        pass
    try:
        for t in ("Accept", "Terima", "Allow all", "Setujui semua", "Got it"):
            t_clicked = await _click_exact_text(page, (t,))
            if t_clicked:
                logger.info(f"Meta: Dialog/banner ditutup via '{t_clicked}'.")
                await asyncio.sleep(1)
                return
    except Exception:
        pass


async def _find_upload_input(page, timeout=60000):
    """Cari input[type='file'] (hidden pun bisa dipakai). Kembalikan locator atau None."""
    deadline = time.time() + timeout / 1000
    while time.time() < deadline:
        try:
            loc = page.locator("input[type='file']")
            n = await loc.count()
            if n > 0:
                for i in range(n):
                    el = loc.nth(i)
                    try:
                        if await el.is_visible():
                            return el
                    except Exception:
                        continue
                return loc.first
        except Exception:
            pass
        await asyncio.sleep(2)
    return None


async def _click_create_reel(page):
    """Fallback: jika composer belum terbuka, klik 'Create reel' / 'Buat Reel'."""
    for t in ("Create reel", "Buat Reel", "Buat reel", "Reels", "Reel"):
        try:
            loc = page.get_by_text(t, exact=True)
            n = await loc.count()
            for i in range(n):
                el = loc.nth(i)
                try:
                    if not await el.is_visible():
                        continue
                    await el.click(timeout=3000)
                    logger.info(f"Meta: Klik '{t}' (membuka composer).")
                    await asyncio.sleep(5)
                    return True
                except Exception:
                    continue
        except Exception:
            continue
    return False


async def _click_upload_button(page):
    """Klik tombol 'Tambahkan Video' / 'Add Video' di area Media composer (BUKAN input file).
    Kembalikan True jika ada yang berhasil diklik."""
    for t in ("Tambahkan Video", "Add Video", "Tambahkan Foto", "Add Photo"):
        try:
            loc = page.get_by_text(t, exact=True)
            n = await loc.count()
            for i in range(n):
                el = loc.nth(i)
                try:
                    if not await el.is_visible():
                        continue
                    await el.scroll_into_view_if_needed()
                    await el.click(timeout=5000)
                    logger.info(f"Meta: Tombol upload '{t}' diklik.")
                    return True
                except Exception:
                    continue
        except Exception:
            continue
    return False


async def _upload_via_button(page, video_path):
    """
    Klik tombol 'Tambahkan Video' lalu tangani file chooser Playwright.
    Composer Meta terbaru TIDAK punya input[type='file'] sejak awal — input baru
    muncul/dipicu setelah tombol upload diklik.
    Kembalikan:
      True   -> file berhasil diset lewat file chooser
      None   -> tombol diklik tapi chooser tidak muncul (input mungkin kini ada)
      False  -> tidak ada tombol yang bisa diklik
    """
    for t in ("Tambahkan Video", "Add Video", "Tambahkan Foto", "Add Photo"):
        try:
            loc = page.get_by_text(t, exact=True)
            n = await loc.count()
            for i in range(n):
                el = loc.nth(i)
                try:
                    if not await el.is_visible():
                        continue
                    try:
                        async with page.expect_file_chooser(timeout=8000) as fc_info:
                            await el.click(timeout=5000)
                        chooser = await fc_info.value
                        await chooser.set_files(video_path)
                        logger.info(f"Meta: File di-upload via '{t}' (file chooser).")
                        return True
                    except Exception:
                        # Chooser tidak muncul — input mungkin langsung tersedia di DOM
                        logger.info(f"Meta: Klik '{t}' tanpa file chooser; cek input biasa.")
                        return None
                except Exception:
                    continue
        except Exception:
            continue
    return False


async def _find_caption_editor(page):
    """Cari editor caption yang terlihat; utamakan yang bertanda placeholder/aria-label caption."""
    selectors = [
        "[data-lexical-editor]",
        'div[contenteditable="true"][role="textbox"]',
        'div[role="textbox"][contenteditable="true"]',
        'div[contenteditable="true"]',
        "textarea",
    ]
    candidates = []
    for sel in selectors:
        try:
            loc = page.locator(sel)
            n = min(await loc.count(), 10)
            for i in range(n):
                el = loc.nth(i)
                try:
                    if not await el.is_visible():
                        continue
                    ph = ""
                    for attr in ("placeholder", "aria-label", "data-placeholder"):
                        try:
                            ph = (await el.get_attribute(attr)) or ""
                            if ph:
                                break
                        except Exception:
                            continue
                    box = None
                    try:
                        box = await el.bounding_box()
                    except Exception:
                        pass
                    size_score = 1 if (box and box["width"] >= 200 and box["height"] >= 40) else 0
                    candidates.append((el, (ph or "").lower(), size_score))
                except Exception:
                    continue
        except Exception:
            continue

    def _score(item):
        ph = item[1]
        return (2 if any(k in ph for k in CAPTION_KEYWORDS) else 0) + item[2]

    candidates.sort(key=_score, reverse=True)
    return candidates[0][0] if candidates else None


async def _fill_caption(page, caption, max_len=2200):
    caption = (caption or "").strip()[:max_len]
    editor = await _find_caption_editor(page)
    if editor is None:
        await _page_dump(page, "meta_no_caption_editor")
        logger.warning("Meta: Editor caption tidak ditemukan.")
        return False
    try:
        await editor.click(timeout=5000)
        await page.keyboard.press("Control+A")
        await page.keyboard.press("Backspace")
        await page.keyboard.type(caption, delay=3)
        logger.info(f"Meta: Caption diisi ({len(caption)} karakter).")
        return True
    except Exception as e:
        logger.warning(f"Meta: Gagal ketik caption ({e}); coba JS fallback...")
        try:
            ok = await page.evaluate(
                """(txt) => {
                    const el = document.querySelector('[data-lexical-editor], '
                        + 'div[contenteditable="true"][role="textbox"], div[contenteditable="true"]');
                    if (!el) return false;
                    el.focus();
                    el.textContent = txt;
                    el.dispatchEvent(new Event('input', { bubbles: true }));
                    return true;
                }""",
                caption,
            )
            return bool(ok)
        except Exception as e2:
            logger.warning(f"Meta: JS fallback caption juga gagal: {e2}")
            return False


async def _wait_video_ready(page, timeout=480):
    """Tunggu upload/proses video selesai sebelum mengisi caption & klik Share.
    Timeout default 480 dtk (8 mnt) — video Reels besar sering butuh waktu lama
    diproses Meta; timeout 240 dtk sebelumnya membuat part besar gagal terus."""
    start = time.time()
    deadline = start + timeout
    last_log = 0.0
    while time.time() < deadline:
        try:
            body = await page.evaluate("() => document.body ? document.body.innerText.slice(0, 3000) : ''")
            low = body.lower()
            for kw in ("upload failed", "gagal mengunggah", "tidak didukung",
                       "file format not supported", "error uploading"):
                if kw in low:
                    logger.error(f"Meta: Terdeteksi error video: {kw}")
                    return False
        except Exception:
            pass

        has_busy = False
        try:
            pbar = page.locator("[role='progressbar']")
            n = await pbar.count()
            for i in range(n):
                if await pbar.nth(i).is_visible():
                    has_busy = True
                    break
        except Exception:
            pass

        if not has_busy:
            try:
                busy_txt = await page.evaluate(
                    """() => {
                        const kws = ['processing', 'memproses', 'uploading', 'mengunggah',
                                     'publishing', 'menerbitkan', 'creating your reel', 'menyiapkan'];
                        const els = document.querySelectorAll('div, span');
                        for (const el of els) {
                            if (el.offsetParent === null || el.children.length > 0) continue;
                            const t = (el.textContent || '').trim().toLowerCase();
                            if (t && kws.some(k => t.includes(k))) return t;
                        }
                        return '';
                    }"""
                )
                if busy_txt:
                    has_busy = True
                    now = time.time()
                    if now - last_log > 10:
                        logger.info(f"Meta: Masih memproses video... ('{busy_txt[:60]}')")
                        last_log = now
            except Exception:
                pass

        editor = await _find_caption_editor(page)

        # Sinyal terkuat: tombol Share/Next sudah VISIBLE + ENABLED (artinya video siap diposting)
        share_ready = False
        try:
            for t in ("Share", "Bagikan", "Terbitkan", "Publish"):
                sb = page.get_by_text(t, exact=True).first
                if await sb.count() > 0 and await sb.is_visible() and await sb.is_enabled():
                    share_ready = True
                    break
        except Exception:
            pass

        if share_ready and editor is not None:
            logger.info("Meta: Video selesai diproses — tombol publikasi sudah aktif.")
            return True

        # Fallback (alur 'Next'): tidak ada sinyal sibuk, editor caption siap, dan sudah lewat
        # jeda minimum sejak upload agar tidak menyala terlalu dini.
        elapsed = time.time() - start
        if not has_busy and editor is not None and elapsed >= 15:
            logger.info("Meta: Tidak ada sinyal pemrosesan & editor siap — lanjut (fallback).")
            return True

        await asyncio.sleep(3)

    logger.warning("Meta: Timeout menunggu video selesai diproses.")
    return False


async def _toggle_brand_rows(page, brand):
    """JS: matikan toggle/checkbox akun yang teksnya mengandung 'brand'. Kembalikan jumlah dimatikan."""
    try:
        return await page.evaluate(
            """(brand) => {
                const els = document.querySelectorAll(
                    "[role='checkbox'], [role='switch'], [aria-checked], [role='menuitemcheckbox']");
                let n = 0;
                for (const el of els) {
                    if (el.offsetParent === null) continue;
                    const txt = (el.textContent || '').toLowerCase();
                    if (!txt.includes(brand)) continue;
                    if (el.getAttribute('aria-checked') === 'true') {
                        el.click();
                        n += 1;
                    }
                }
                return n;
            }""",
            brand,
        )
    except Exception:
        return 0


async def _set_meta_destinations(page, platform):
    """Best-effort: pastikan posting hanya ke Facebook."""
    # Matikan toggle Instagram jika ada (posting hanya ke FB)
    brand_to_remove = "instagram"
    logger.info(f"Meta: Memastikan posting hanya ke Facebook (menonaktifkan '{brand_to_remove}' jika ada).")

    unchecked = await _toggle_brand_rows(page, brand_to_remove)
    if unchecked == 0:
        # Toggle tidak terlihat langsung — coba buka dropdown 'Posting ke' lalu cari lagi
        try:
            if await _click_exact_text(page, ("Posting ke", "Post to", "Where to post")):
                await asyncio.sleep(1)
                unchecked = await _toggle_brand_rows(page, brand_to_remove)
                await page.keyboard.press("Escape")
        except Exception:
            pass

    if unchecked:
        logger.info(f"Meta: {unchecked} akun '{brand_to_remove}' dinonaktifkan.")
    else:
        # Tidak ada toggle yang ditemukan — tujuan tidak terkontrol. Beri tahu jelas
        # daripada diam-diam posting ke akun yang salah.
        await _page_dump(page, "meta_destination_uncontrolled")
        logger.warning(
            f"Meta: Toggle akun '{brand_to_remove}' tidak ditemukan sehingga tujuan akun "
            f"TIDAK dikontrol (default Business Suite = semua akun terhubung). "
            f"Periksa screenshot meta_destination_uncontrolled*.png — jika menginginkan "
            f"posting hanya ke {platform.upper()}, sesuaikan centang akun secara manual."
        )


async def _click_share_flow(page):
    """
    Klik alur publish Meta:
      1. 'Bagikan' utama (bar atas) membuka panel konfirmasi.
      2. Di panel, tombol publish sesungguhnya adalah 'Bagikan' PALING BAWAH
         (bukan 'Bagikan sekarang' yang hanya opsi radio penjadwalan).
      3. Juga menangani alur bertahap via 'Next'/'Berikutnya'.
    Kembalikan teks tombol terakhir yang diklik (atau None).
    """
    primary = ("Share", "Bagikan", "Terbitkan", "Publish")
    confirm = ("Share now", "Bagikan sekarang", "Publish now", "Terbitkan sekarang", "Post now")
    secondary = ("Next", "Selanjutnya", "Lanjut", "Continue", "Berikutnya")
    last_clicked = None
    deadline = time.time() + 150
    while time.time() < deadline:
        # 0) Panel konfirmasi terbuka (kini ada >1 'Bagikan'/'Share')?
        #    -> klik yang PALING BAWAH = tombol publish final.
        for pt in ("Bagikan", "Share"):
            try:
                loc = page.get_by_text(pt, exact=True)
                n = await loc.count()
                if n >= 2:
                    await loc.nth(n - 1).click(timeout=5000)
                    logger.info(f"Meta: Tombol '{pt}' (bawah panel) diklik — publish final.")
                    return pt
            except Exception:
                continue

        # 1) Tombol utama — klik 'Bagikan' (membuka panel / publish langsung)
        t = await _click_exact_text(page, primary, prefer_last=True)
        if t:
            last_clicked = t
            logger.info(f"Meta: Tombol '{t}' diklik.")
            await asyncio.sleep(3)
            continue

        # 2) Alur bertahap: Next / Berikutnya
        t = await _click_exact_text(page, secondary)
        if t:
            last_clicked = t
            logger.info(f"Meta: Melanjutkan alur via '{t}'...")
            await asyncio.sleep(2)
            continue

        # 3) Konfirmasi berlabel lain (variasi UI)
        tc = await _click_exact_text(page, confirm, exact=False)
        if tc:
            last_clicked = tc
            logger.info(f"Meta: Konfirmasi '{tc}' diklik.")
            await asyncio.sleep(2)
            continue

        await asyncio.sleep(3)

    # Jika tidak ada tombol publish yang terkonfirmasi, tetap anggap aksi terakhir
    # sudah terjadi agar part tidak di-retry (menghindari posting ganda).
    return last_clicked


async def _wait_post_confirmed(page, timeout=90):
    """Tunggu sinyal sukses setelah klik Share.
    Nilai kembali:
      True  -> konfirmasi terbit terdeteksi
      False -> timeout (tidak yakin; anti double-post -> dianggap berhasil)
      "error" -> kegagalan publikasi EKSPLISIT terdeteksi -> wajib di-retry
    """
    error_keywords = (
        "couldn't share", "could not share", "share failed", "gagal berbagi",
        "gagal membagikan", "gagal terbit", "gagal memublikasikan",
        "tidak dapat dibagikan", "tidak bisa dibagikan", "error posting",
        "erro ao publicar", "publication failed", "something went wrong",
        "terjadi kesalahan saat membagikan", "coba lagi nanti", "try again later",
    )
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            body = await page.evaluate("() => document.body ? document.body.innerText.slice(0, 6000) : ''")
            low = body.lower()
            for ek in error_keywords:
                if ek in low:
                    logger.error(f"Meta: Terdeteksi kegagalan publikasi eksplisit ('{ek}').")
                    return "error"
            for kw in ("your reel was shared", "reel was shared", "your reel is live",
                       "posted to", "berhasil dibagikan", "reel dibagikan", "reel terbit",
                       "video terbit", "dibagikan ke", "sukses dibagikan", "terkirim",
                       "reel sedang diproses", "your reel is being processed",
                       "akan diterbitkan", "will be published"):
                if kw in low:
                    logger.info(f"Meta: Konfirmasi terbit terdeteksi ('{kw}').")
                    # Tutup dialog sukses biar halaman bersih
                    for close_t in ("Selesai", "Done", "Tutup", "Close"):
                        try:
                            if await _click_exact_text(page, (close_t,)):
                                logger.info(f"Meta: Dialog sukses ditutup via '{close_t}'.")
                                break
                        except Exception:
                            continue
                    return True
            if "reels_composer" not in page.url:
                logger.info("Meta: Halaman berpindah dari composer — asumsi posting berhasil.")
                return True
        except Exception:
            pass
        await asyncio.sleep(3)
    return False


async def upload_meta_reels(page, video_path, caption, platform="facebook"):
    """
    Upload Reels ke Meta Business Suite (Facebook).

    Platform: 'facebook' atau 'both' (fb + ig).
    Alur: buka composer -> upload file -> tunggu proses selesai -> isi caption ->
          atur tujuan akun -> klik Share -> tunggu konfirmasi.
    Setiap kegagalan disimpan sebagai screenshot + dump teks di folder debug_meta/.
    """
    logger.info(f"Meta ({platform}): Membuka Reels Composer...")
    try:
        await page.goto(META_COMPOSER_URL, wait_until="domcontentloaded", timeout=90000)
    except Exception as e:
        logger.warning(f"Meta: Gagal membuka composer ({e}); coba halaman utama...")
        try:
            await page.goto(META_HOME_URL, wait_until="domcontentloaded", timeout=90000)
            await _click_create_reel(page)
        except Exception as e2:
            logger.error(f"Meta: Gagal membuka Meta Business Suite: {e2}")
            return False
    await asyncio.sleep(6)

    # 1. Redirect ke login / checkpoint?
    if _looks_like_login(page):
        await _page_dump(page, "meta_need_login")
        logger.error("Meta: Diarahkan ke halaman login — sesi kedaluwarsa. "
                     "Jalankan BUKA_LOGIN_SOSMED.bat lalu login Facebook.")
        return False

    # 2. Tutup dialog penghalang (account chooser, banner consent)
    await _dismiss_blocking_dialogs(page)

    # 3. Temukan & picu area upload (composer terbaru butuh klik tombol 'Tambahkan Video'
    #    sebelum input[type='file'] tersedia — lihat hasil mode --probe).
    uploaded_via_chooser = False
    file_input = await _find_upload_input(page, timeout=15000)

    if file_input is None:
        logger.warning("Meta: Input file belum terlihat — klik tombol 'Tambahkan Video'...")
        up = await _upload_via_button(page, video_path)
        if up is True:
            uploaded_via_chooser = True
        else:
            file_input = await _find_upload_input(page, timeout=20000)

    if file_input is None and not uploaded_via_chooser:
        logger.warning("Meta: Masih belum ada; coba fallback klik 'Buat Reel'...")
        await _click_create_reel(page)
        await _dismiss_blocking_dialogs(page)
        file_input = await _find_upload_input(page, timeout=30000)

    # 4. Suntikkan file video
    if uploaded_via_chooser:
        logger.info(f"Meta: File disuntikkan via file chooser: {video_path}")
    elif file_input is not None:
        try:
            await file_input.set_input_files(video_path)
            logger.info(f"Meta: File disuntikkan ke composer: {video_path}")
        except Exception as e:
            logger.error(f"Meta: Gagal menyuntikkan file: {e}")
            return False
    else:
        await _page_dump(page, "meta_no_upload_area")
        logger.error("Meta: Tidak menemukan area upload (input[type='file'] / tombol "
                     "'Tambahkan Video'). Lihat screenshot/dump di folder debug_meta/.")
        return False

    await asyncio.sleep(4)
    await _page_dump(page, "meta_after_upload")

    # 5. Tunggu video selesai diproses sebelum isi caption/share
    if not await _wait_video_ready(page):
        await _page_dump(page, "meta_processing_timeout")
        return False

    # 6. Isi caption (Ditingkatkan dengan AI)
    # Pisahkan title dan description jika dikirim sebagai satu string gabungan
    parts = caption.split('\n\n', 1)
    title_part = parts[0]
    desc_part = parts[1] if len(parts) > 1 else ""
    
    enhanced_caption = await asyncio.to_thread(_get_ai_enhanced_caption, title_part, desc_part)
    await _fill_caption(page, enhanced_caption)


    # 7. Atur tujuan akun (FB saja / IG saja / keduanya)
    await _set_meta_destinations(page, platform)

    # 8. Klik alur Share
    clicked = await _click_share_flow(page)
    if not clicked:
        await _page_dump(page, "meta_no_share_button")
        logger.error("Meta: Tombol Share/Next tidak ditemukan atau tidak aktif. "
                     "Lihat screenshot/dump di folder debug_meta/.")
        return False

    # 9. Tunggu konfirmasi terbit
    confirm = await _wait_post_confirmed(page)
    if confirm is True:
        logger.info(f"Meta ({platform}): REELS BERHASIL DITERBITKAN.")
    elif confirm == "error":
        await _page_dump(page, "meta_share_error")
        logger.error(f"Meta ({platform}): Terdeteksi KEGAGALAN publikasi — part TIDAK ditandai "
                     "sukses dan akan dicoba ulang otomatis pada sesi berikutnya.")
        return False
    else:
        await _page_dump(page, "meta_after_share_no_confirm")
        logger.warning("Meta: Share sudah diklik tetapi konfirmasi tidak terdeteksi. "
                       "Kemungkinan besar berhasil — cek akun untuk memastikan.")
    return True


async def main_uploader_detailed(video_path, title, description,
                                 targets=["facebook"],
                                 playlist=None, premiere=False):
    """
    Upload ke platform Facebook dan laporkan hasil PER-PLATFORM.
    Program ini HANYA menangani Facebook.

    Mengembalikan dict {platform: bool} untuk setiap platform yang DIMINTA:
      - True  -> berhasil (atau terverifikasi sudah terbit)
      - False -> gagal / profil belum ada
    Platform yang tidak diminta TIDAK disertakan dalam hasil.

    Penting: pemanggil (auto_upload_trigger / batch_clipper_fb) harus memakai
    hasil ini bersama upload_tracker.py agar part hanya dianggap selesai jika
    SEMUA platform sukses, dan retry hanya mengerjakan platform yang tersisa.
    """
    if not os.path.exists(video_path):
        logger.error(f"File video tidak ditemukan: {video_path}")
        return {}

    results = {}

    async with async_playwright() as p:
        # Meta (FB & IG) Upload
        meta_targets = [t for t in targets if t == "facebook"]
        if meta_targets:
            profile_meta = os.path.join(PROFILES_DIR, "FBautomation")
            if not os.path.exists(profile_meta):
                profile_meta = os.path.join(PROFILES_DIR, "IGautomation")

            if os.path.exists(profile_meta):
                logger.info(f"--- MEMULAI UPLOAD META ({', '.join(meta_targets)}) ---")
                context = None
                try:
                    # Randomized Delay untuk Anti-Spam
                    # Memberikan jeda acak antara 30 hingga 120 detik sebelum membuka browser
                    # untuk menghindari pola perilaku bot yang terlalu kaku.
                    delay = random.randint(30, 120)
                    logger.info(f"Anti-Spam: Menunggu {delay} detik sebelum memulai upload...")
                    await asyncio.sleep(delay)

                    context, page, browser_label = await launch_profile_browser(p, profile_meta)

                    logger.info(f"Browser yang dipakai: {browser_label}")
                    meta_platform = "facebook"
                    res = await upload_meta_reels(
                        page, video_path, f"{title}\n\n{description}",
                        platform=meta_platform,
                    )
                    # Satu aksi composer Meta = semua target Meta yang diminta
                    for mt in meta_targets:
                        results[mt] = bool(res)
                except Exception as e:
                    logger.error(f"Gagal saat proses Meta: {e}")
                    for mt in meta_targets:
                        results[mt] = False
                finally:
                    if context:
                        await context.close()
                        logger.info("Browser context Meta ditutup.")
            else:
                logger.warning("Profil Meta (FB/IG) tidak ditemukan. Skip.")
                for mt in meta_targets:
                    results[mt] = False

    # CATATAN: Secure DNS (DNS-over-HTTPS) sengaja dibiarkan aktif — DNS sistem
    # mesin ini tidak bisa me-resolve www.facebook.com, sehingga DoH dibutuhkan
    # terus agar halaman login & upload Meta bisa dibuka.
    return results


async def main_uploader(video_path, title, description,
                        targets=["facebook"],
                        playlist=None, premiere=False):
    """
    Versi ringkas main_uploader_detailed: mengembalikan True HANYA jika SEMUA
    platform yang diminta berhasil. (Pemanggil baru sebaiknya memakai
    main_uploader_detailed + upload_tracker agar tidak ada video terlewat.)
    """
    results = await main_uploader_detailed(video_path, title, description,
                                           targets=targets, playlist=playlist,
                                           premiere=premiere)
    requested = [t for t in targets if t in results]
    if not requested:
        return False
    return all(results.get(t) for t in requested)


async def probe_meta_composer():
    """
    MODE DIAGNOSA (tanpa upload): buka Reels Composer, periksa elemen kunci,
    simpan screenshot + dump teks ke debug_meta/, lalu cetak ringkasannya.
    Dipakai untuk memastikan kondisi halaman Meta saat ini (login? composer? elemen?)
    sehingga selector pada upload_meta_reels bisa disesuaikan bila Meta mengubah UI.
    """
    profile_dir = os.path.join(PROFILES_DIR, "FBautomation")
    if not os.path.exists(profile_dir):
        logger.error("Profil Meta tidak ditemukan. Login dulu via BUKA_LOGIN_SOSMED.bat.")
        return False

    print("=" * 62)
    print("   MODE DIAGNOSA: PEMERIKSAAN COMPOSER META BUSINESS SUITE")
    print("   (tidak mengunggah apa pun — hanya inspeksi halaman)")
    print("=" * 62)

    async with async_playwright() as p:
        context = None
        try:
            context, page, browser_label = await launch_profile_browser(p, profile_dir)
            logger.info(f"Browser: {browser_label}")
            print("[*] Membuka Reels Composer...")
            await page.goto(META_COMPOSER_URL, wait_until="domcontentloaded", timeout=90000)
            await asyncio.sleep(10)

            url = page.url
            try:
                title = await page.title()
            except Exception:
                title = "(tidak terbaca)"

            print(f"\n[*] URL akhir     : {url}")
            print(f"[*] Judul halaman : {title}")
            print(f"[*] Login?        : {'YA (redirect login/checkpoint)' if _looks_like_login(page) else 'tidak'}")

            file_input = await _find_upload_input(page, timeout=15000)
            print(f"[*] Area upload (input[type='file']): {'DITEMUKAN' if file_input else 'tidak ada'}")

            upload_btn = await _has_visible_text(
                page, ("Tambahkan Video", "Add Video", "Tambahkan Foto", "Add Photo"))
            print(f"[*] Tombol 'Tambahkan Video/Foto': "
                  f"{'DITEMUKAN (' + upload_btn + ')' if upload_btn else 'tidak ada'}")

            # Uji aman: klik tombol upload & cek apakah input file muncul.
            # TIDAK memilih file apa pun — tidak ada yang diunggah.
            if not file_input and upload_btn:
                print("[*] Uji klik tombol upload (tanpa memilih file) untuk memastikan input muncul...")
                if await _click_upload_button(page):
                    await asyncio.sleep(2)
                    file_input2 = await _find_upload_input(page, timeout=8000)
                    print(f"[*] Input file SETELAH klik tombol: "
                          f"{'DITEMUKAN' if file_input2 else 'masih tidak ada'}")
                    file_input = file_input2

            post_to = await _has_visible_text(page, ("Posting ke", "Post to", "Where to post"))
            print(f"[*] Panel 'Posting ke' (tujuan akun): "
                  f"{'DITEMUKAN (' + post_to + ')' if post_to else 'tidak ada'}")

            next_btn = await _has_visible_text(page, ("Berikutnya", "Next", "Selanjutnya"))
            print(f"[*] Tombol Berikutnya/Next: "
                  f"{'DITEMUKAN (' + next_btn + ')' if next_btn else 'tidak ada'}")

            editor = await _find_caption_editor(page)
            print(f"[*] Editor caption: {'DITEMUKAN' if editor else 'tidak ada'}")

            share_btn = await _has_visible_text(page, ("Share", "Bagikan", "Terbitkan"))
            print(f"[*] Tombol Share/Bagikan: {'DITEMUKAN (' + share_btn + ')' if share_btn else 'tidak ada'}")

            await _page_dump(page, "probe")
            print(f"\n[+] Screenshot & dump teks disimpan di folder: {DEBUG_DIR}")
            print("    Buka screenshot-nya untuk melihat kondisi halaman saat ini.")
            print("    - Jika halaman login/blank        -> sesi FB perlu login ulang (BUKA_LOGIN_SOSMED.bat).")
            print("    - Jika composer terbuka tanpa tombol tertentu -> kirim isi file page_probe_*.txt")
            return True
        except Exception as e:
            logger.error(f"Mode diagnosa gagal: {e}")
            return False
        finally:
            if context:
                try:
                    await context.close()
                except Exception:
                    pass
            print("[*] Browser ditutup. TIDAK ada yang diunggah.")


async def test_meta_session():
    """
    MODE UJI (tanpa upload): buka profil Meta (FBautomation) dan Reels Composer,
    lalu cek apakah sesi sudah login (halaman composer muncul, bukan halaman login).
    Tidak mengunggah apa pun — hanya verifikasi kesiapan profil untuk uploader.
    Mengembalikan True jika sudah login.
    """
    profile_dir = os.path.join(PROFILES_DIR, "FBautomation")
    if not os.path.exists(profile_dir):
        logger.error("Profil Meta tidak ditemukan. Jalankan BUKA_LOGIN_SOSMED.bat dan login Facebook dulu.")
        return False

    print("=" * 60)
    print("   MODE UJI: CEK SESI META (TANPA MENGUNGGAH)")
    print("=" * 60)
    result = False
    async with async_playwright() as p:
        context = None
        try:
            context, page, browser_label = await launch_profile_browser(p, profile_dir)
            logger.info(f"Browser: {browser_label} | Profil: {os.path.basename(profile_dir)}")

            print("[*] Membuka Reels Composer Meta (business.facebook.com)...")
            await page.goto("https://business.facebook.com/latest/reels_composer",
                            wait_until="domcontentloaded", timeout=60000)
            await asyncio.sleep(8)  # Tunggu redirect / render

            url = page.url
            try:
                title = await page.title()
            except Exception:
                title = "(tidak terbaca)"

            # Sinyal 1: URL mengarah ke halaman login/checkpoint?
            need_login = any(s in url.lower() for s in ("login", "checkpoint", "unsupportedbrowser"))

            # Sinyal 2: halaman composer (input file upload) muncul?
            has_uploader = False
            try:
                await page.wait_for_selector("input[type='file']", timeout=20000)
                has_uploader = True
            except Exception:
                pass

            # Sinyal 3: teks halaman (login vs dashboard)
            body_text = ""
            try:
                body_text = await page.evaluate(
                    "() => document.body ? document.body.innerText.slice(0, 400) : ''"
                )
            except Exception:
                pass
            body_lower = body_text.lower()
            has_login_text = any(k in body_lower for k in (
                "log in", "log into", "masuk", "kata sandi", "password", "keep me logged in"))

            print(f"\n[*] URL akhir     : {url}")
            print(f"[*] Judul halaman : {title}")
            print(f"[*] Area upload (input[type=file]): {'DITEMUKAN' if has_uploader else 'tidak ada'}")
            print(f"[*] Diarahkan ke halaman login : {'YA' if need_login else 'tidak'}")

            if has_uploader:
                print("\n[PASS] ✅ SUDAH LOGIN — Reels Composer terbuka, profil siap dipakai uploader.")
                result = True
            elif need_login:
                print("\n[FAIL] ❌ BELUM LOGIN — halaman mengarahkan ke login.")
                print("       Jalankan BUKA_LOGIN_SOSMED.bat → pilih 1 (Facebook) dan selesaikan login.")
            elif has_login_text:
                print("\n[FAIL] ❌ Terdeteksi halaman LOGIN — sesi belum masuk.")
                print("       Jalankan BUKA_LOGIN_SOSMED.bat → pilih 1 (Facebook) dan selesaikan login.")
            else:
                print("\n[?] TIDAK YAKIN — halaman terbuka tapi sinyal tidak jelas.")
                print(f"    Cuplikan teks halaman: {body_text[:120]!r}")
        except Exception as e:
            logger.error(f"Mode uji gagal: {e}")
        finally:
            if context:
                try:
                    await context.close()
                except Exception:
                    pass
                print("[*] Browser ditutup. TIDAK ada yang diunggah.")
    return result


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] in ("--probe", "--probe-meta", "--diag"):
        # Mode DIAGNOSA: buka composer, periksa elemen, simpan screenshot + dump halaman
        ok = asyncio.run(probe_meta_composer())
        sys.exit(0 if ok else 1)
    if len(sys.argv) >= 2 and sys.argv[1] in ("--test", "--test-fb", "--test-meta"):
        # Mode UJI: cek sesi Meta tanpa mengunggah apa pun
        ok = asyncio.run(test_meta_session())
        sys.exit(0 if ok else 1)
    if len(sys.argv) < 4:
        print("Usage:")
        print("  python social_uploader.py --probe                            # diagnosa composer Meta (tanpa upload)")
        print("  python social_uploader.py --test                             # uji sesi Meta (tanpa upload)")
        print("  python social_uploader.py <video> <judul> <deskripsi>          # lalu PILIH tujuan upload")
        print("  python social_uploader.py <video> <judul> <deskripsi> <targets> # targets: facebook")
        print("Example: python social_uploader.py clip.mp4 'My Title' 'My Desc' 'facebook'")
        sys.exit(1)

    v_path = sys.argv[1]
    v_title = sys.argv[2]
    v_desc = sys.argv[3]
    if len(sys.argv) > 4:
        v_targets = sys.argv[4].split(",")
    else:
        # Menu pilihan tujuan upload (program KHUSUS Meta: FB & IG)
        print("\n" + "=" * 55)
        print("   PILIH TUJUAN UPLOAD (Meta: Facebook)")
        print("=" * 55)
        print("  1. Facebook")
        print("  0. Batal")
        pilihan = input("Pilihan (0-1): ").strip()
        tujuan = {
            "1": ["facebook"],
        }
        if pilihan not in tujuan:
            print("Dibatalkan.")
            sys.exit(1)
        v_targets = tujuan[pilihan]
        print(f"[*] Tujuan upload: {', '.join(v_targets)}")

    asyncio.run(main_uploader(v_path, v_title, v_desc, v_targets))