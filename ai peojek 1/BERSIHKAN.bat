@echo off
title AI Clipper - BERSIHKAN SEMUA SAMPAH
:: Berpindah ke folder proyek ini sendiri agar portabel
cd /d "%~dp0"

echo ============================================================
echo   PEMBERSIHAN SAMPAH PROYEK AI CLIPPER
echo ============================================================
echo.
echo Script ini akan menghapus:
echo   - File .part (download tidak lengkap)
echo   - File _meta.json (metadata cache)
echo   - Folder debug_meta (screenshot & text debug)
echo   - Folder output_clips (hasil klip viral sementara)
echo   - File temp fbupload_*TEMP* di root (render gagal)
echo   - Cache transkripsi
echo   - __pycache__
echo.
echo [AMAN] TIDAK menghapus:
echo   - Video sumber di downloads/ (masih dibutuhkan untuk resume)
echo   - Riwayat upload (upload_history.json)
echo   - Folder automasi/done/ (arsip upload)
echo   - File konfigurasi (.env, .json lainnya)
echo.
echo ============================================================

:: 1. Hapus file .part
echo.
echo [1/7] Membersihkan file .part ...
del /q downloads\*.part 2>nul
echo   Selesai.

:: 2. Hapus file _meta.json
echo [2/7] Membersihkan file _meta.json ...
for %%f in (downloads\*_meta.json) do del /q "%%f" 2>nul
echo   Selesai.

:: 3. Hapus debug_meta
echo [3/7] Membersihkan folder debug_meta ...
if exist debug_meta (
    del /q debug_meta\*.* 2>nul
    echo   Selesai.
) else (
    echo   Sudah kosong.
)

:: 4. Hapus output_clips
echo [4/7] Membersihkan folder output_clips ...
if exist output_clips (
    rd /s /q output_clips 2>nul
    mkdir output_clips 2>nul
    echo   Selesai.
) else (
    echo   Sudah kosong.
)

:: 5. Hapus file temp di root
echo [5/7] Membersihkan file temp fbupload ...
for %%f in (fbupload_*TEMP*.mp4) do (
    del /q "%%f" 2>nul
)
echo   Selesai.

:: 6. Hapus cache transkripsi
echo [6/7] Membersihkan cache transkripsi ...
if exist cache\transcriptions (
    del /q cache\transcriptions\*.* 2>nul
    echo   Selesai.
) else (
    echo   Sudah kosong.
)

:: 7. Hapus __pycache__
echo [7/7] Membersihkan __pycache__ ...
if exist __pycache__ (
    rd /s /q __pycache__ 2>nul
    echo   Selesai.
) else (
    echo   Sudah kosong.
)

echo.
echo ============================================================
echo   PEMBERSIHAN SELESAI!
echo ============================================================
echo.
echo   Untuk pembersihan MENDALAM (hapus juga video sumber),
echo   jalankan: python bersihkan_dalam.py
echo.
pause
