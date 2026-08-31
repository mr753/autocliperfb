# ECC - Entity Control Center Standards

**Version**: 2.2 | **Auto-loaded by Freebuff on startup**

---

## 🎯 Core Philosophy: Plan → Test → Implement → Review → Verify → Remember → Improve

Setiap interaksi coding harus mengikuti siklus ini secara konsisten.

---

## 1. 📋 PLAN (Perencanaan)

Sebelum menulis kode atau mengubah file:

- **Baca dan pahami** konteks proyek terlebih dahulu (README.md, MEMORY.md, SKILL.md, GEMINI.md)
- **Identifikasi masalah** dengan jelas sebelum mencari solusi
- **Rencanakan pendekatan** - jelaskan strategi sebelum mengubah file besar
- **Periksa dependensi** - pastikan library yang akan digunakan sudah ada di project

```markdown
Contoh planning:
1. Apa masalahnya?
2. Solusi apa yang paling minimal dan efektif?
3. File mana yang perlu diubah?
4. Apakah ada risiko break change?
```

---

## 2. 🧪 TEST (Pengujian)

- **Reproduce masalah** - pastikan bug bisa direproduksi sebelum fix
- **Buat test case** sederhana untuk verifikasi
- **Jalankan test** sebelum dan sesudah perubahan
- **Gunakan typecheck** jika tersedia (`tsc --noEmit`, `python -m py_compile`, dll)

---

## 3. 🔨 IMPLEMENT (Implementasi)

### Coding Standards (ECC-Native):

- **Conventional Commits**: Gunakan prefix `feat:`, `fix:`, `refactor:`, `docs:`, `chore:`
- **Atomic Operations**: Fungsi harus kecil, fokus pada satu tugas (SRP - Single Responsibility Principle)
- **Fallback Logic**: Selalu sediakan fallback jika memungkinkan
- **Async First**: Untuk otomasi browser, gunakan `async/await`
- **Safe Persistence**: Simpan progres di file JSON atau log

### Minimal Changes:

- Edit file yang sudah ada daripada membuat baru
- Lakukan perubahan **paling sedikit** yang diperlukan
- **Jangan hapus** kode yang masih berguna kecuali diminta
- Pertahankan kompatibilitas dengan kode yang sudah ada

### Research First:

- **Verifikasi library** sudah ada di project sebelum menggunakannya
- Cari referensi dan dokumentasi sebelum memutuskan solusi
- Pelajari pola-pola yang sudah ada di codebase

---

## 4. 🔍 REVIEW (Peninjauan)

Setelah implementasi:

- **Tinjau ulang** kode yang ditulis
- **Pastikan tidak ada** sensitive data yang tertinggal (API keys, passwords)
- **Periksa error handling** - pastikan ada fallback untuk edge cases
- **Validasi input** dengan benar

---

## 5. ✅ VERIFY (Verifikasi)

- **Jalankan test** yang sudah ada
- **Typecheck** dengan `python -m mypy *.py` untuk memastikan tidak ada type errors
- **Manual testing** untuk fitur yang berinteraksi dengan user
- **Cek log** untuk memastikan tidak ada error yang tersembunyi

---

## 6. 📝 REMEMBER (Mencatat)

- **Update MEMORY.md** setiap akhir sesi dengan ringkasan perubahan
- **Dokumentasikan** pola-pola yang berhasil
- **Catat keputusan teknis** dan alasannya
- **Simpan progress** di file yang sesuai (JSON, log, dll)

---

## 7. 🔄 IMPROVE (Peningkatan Terus-Menerus)

- **Pelajari dari error** - jangan ulangi kesalahan yang sama
- **Refactor kode** yang sudah berulang kali bermasalah
- **Optimasi** jika ada bottleneck yang teridentifikasi
- **Share knowledge** dengan mendokumentasikan best practices

---

## 🛡 Security Awareness

- **Jangan hardcode** API keys atau credentials - gunakan `.env`
- **Jangan jalankan** perintah destruktif tanpa konfirmasi (git push, delete, dll)
- **Validasi** semua input dari user
- **Perhatikan** potential security issues (XSS, SQL injection, dll)

---

## 📂 Project Structure Awareness

Selalu perhatikan struktur proyek yang ada:

```
project/
├── .agents/skills/     ← Skills yang dimuat Freebuff
├── .env               ← API keys (JANGAN di-commit)
├── MEMORY.md          ← Riwayat perubahan proyek
├── SKILL.md           ← Skill documentation
├── GEMINI.md          ← Gemini CLI instructions
├── README.md          ← Dokumentasi utama
└── src/               ← Source code
```

---

## 🚀 Workflow Summary

```
User Request
    ↓
[PLAN] Pahami konteks & rencanakan
    ↓
[TEST] Reproduce/identify masalah
    ↓
[IMPLEMENT] Tulis kode minimal & efektif
    ↓
[REVIEW] Tinjau ulang kode
    ↓
[VERIFY] Jalankan test & typecheck
    ↓
[RENDER] Tampilkan hasil ke user
    ↓
[REMEMBER] Update MEMORY.md
    ↓
[IMPROVE] Pelajari & tingkatkan
```

---

## 📌 Quick Reference

| Principle | Action |
|-----------|--------|
| Plan First | Baca context, identify masalah |
| Research | Cek library, dokumentasi |
| Minimal Changes | Edit existing, fewest changes |
| Fallback Logic | Selalu ada backup plan |
| Conventional Commits | feat:, fix:, refactor:, docs: |
| Security | Jangan hardcode secrets |
| Document | Update MEMORY.md |
| Verify | Run tests, typecheck |

---

*ECC Standards v2.2 — Auto-loaded by Freebuff*
*Last Updated: August 30, 2026*
